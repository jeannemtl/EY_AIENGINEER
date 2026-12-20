"""Step 23: the evaluation harness. Runs each configuration N times, scores every run,
and writes one report: the evaluation and observability deliverable.

For each configuration (full, no_tools, single_prompt by default):
  - run it N times (step 21), each run with its own outputs and trace;
  - score each run against the ground truth (step 20) and with the judge (step 20a);
  - aggregate variance and requirement overlap (step 21) and the traces (step 22).
The RFP evaluated is the one the ground-truth file names, so a new RFP is evaluated by
pointing the harness at its ground truth. Results go to eval/results/<timestamp>/: results.json (everything) and report.md (the
comparison and observability tables). Run outputs sit in its runs/ folder (git-ignored),
so the report and results can be committed as sample results.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eval.baselines import configurations
from eval.data import load_ground_truth
from eval.judge import judge_summary
from eval.matching import EmbedFn, lexical_embed, llm_judge_match, ollama_embed
from eval.metrics import score_summary
from eval.trace_stats import aggregate_paths
from eval.trace_stats import to_markdown as trace_markdown
from eval.variance import run_trials, summarise_trials
from rfp_agent.config import Config
from rfp_agent.llm import LLMClient, LLMError, OllamaClient, make_client

DEFAULT_CONFIGS = ("full", "no_tools", "single_prompt")


def pick_embedder(cfg: Config, judge_client) -> tuple[EmbedFn, str]:
    """Ollama embeddings if available, else the lexical fallback (labelled in the report)."""
    if hasattr(judge_client, "embed"):
        embed = ollama_embed(judge_client, cfg.embeddings.name)
        try:
            embed(["probe"])
            return embed, cfg.embeddings.name
        except (LLMError, KeyError):
            pass
    return lexical_embed, "lexical (fallback: embedding model unavailable)"


def run_harness(
    cfg: Config,
    n_runs: int = 3,
    config_names: tuple[str, ...] = DEFAULT_CONFIGS,
    use_judge: bool = True,
    client: LLMClient | None = None,
    judge_client: LLMClient | None = None,
    results_root: str = "eval/results",
    ground_truth_path: str = "eval/ground_truth.json",
) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(results_root) / stamp
    out.mkdir(parents=True, exist_ok=True)
    gt = load_ground_truth(ground_truth_path)
    cfg = cfg.override("paths", input=gt.rfp)  # evaluate the RFP the ground truth was written for
    client = client or make_client(cfg.model)
    judge_client = judge_client or OllamaClient(cfg.model, model=cfg.judge.name, temperature=cfg.judge.temperature)
    embed, embed_label = pick_embedder(cfg, judge_client)
    matcher = llm_judge_match(judge_client) if use_judge else None

    results: dict[str, Any] = {"timestamp": stamp, "runs_per_config": n_runs, "generator": client.model,
                               "judge": judge_client.model if use_judge else None, "embeddings": embed_label,
                               "ground_truth": ground_truth_path, "rfp": gt.rfp, "configs": {}}
    for name in config_names:
        runs_root = out / "runs" / name
        runner = configurations(cfg, client, str(runs_root))[name]
        summaries, errors = run_trials(n_runs, runner)
        scores = []
        for s in summaries:
            sc = score_summary(s, gt, embed, cfg.eval.match_threshold, cfg.eval.borderline_threshold, matcher)
            if use_judge:
                try:
                    j = judge_summary(judge_client, s, cfg.paths.prompts)
                    sc["judge"], sc["judge_mean"] = j, j["mean"]
                except Exception as e:  # a judge failure shouldn't lose the run's other scores
                    sc["judge_error"], sc["judge_mean"] = str(e), None
            else:
                sc["judge_mean"] = None
            scores.append(sc)
        trace_dirs = sorted(p for p in (runs_root / "runs").glob("*") if (p / "trace.jsonl").exists())
        results["configs"][name] = {
            "summary": summarise_trials(name, scores, errors, summaries, embed, cfg.eval.match_threshold),
            "observability": aggregate_paths(trace_dirs) if trace_dirs else None,
            "missed_most_often": Counter(m for s in scores for m in s["missed"]).most_common(10),
            "per_run": scores,
        }

    (out / "results.json").write_text(json.dumps(results, indent=2, default=str))
    (out / "report.md").write_text(render_report(results))
    return out


def _fmt(stat: dict[str, float] | None, pct: bool = False) -> str:
    if not stat:
        return "n/a"
    f = (lambda v: f"{v:.0%}") if pct else (lambda v: f"{v:.2f}")
    return f"{f(stat['mean'])} ± {f(stat['std'])}"


def render_report(r: dict[str, Any]) -> str:
    lines = [
        "# Evaluation report\n",
        f"{r['timestamp']} · generator `{r['generator']}` · judge `{r['judge']}` · embeddings `{r['embeddings']}` · "
        f"{r['runs_per_config']} run(s) per configuration · RFP `{r['rfp']}` · ground truth `{r['ground_truth']}`\n",
        "## Quality and cost by configuration\n",
        "| Config | Valid runs | Recall | Precision (grounded) | Precision (vs GT) | Judge (1-5) | Run overlap | "
        "Tokens/run | Wall s/run | Cost/run |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, c in r["configs"].items():
        s, o = c["summary"], c["observability"] or {"totals": {}, "runs": 0}
        m, t, runs = s["metrics"], o["totals"], max(o["runs"], 1)
        tokens = (t.get("input_tokens", 0) + t.get("output_tokens", 0)) // runs
        lines.append(
            f"| {name} | {s['schema_valid_rate']:.0%} of {s['runs']} | {_fmt(m['recall'], True)} | "
            f"{_fmt(m['precision_grounded'], True)} | {_fmt(m['precision_vs_ground_truth'], True)} | "
            f"{_fmt(m['judge_mean'])} | {_fmt(s['requirement_overlap']['overlap'])} | {tokens} | "
            f"{t.get('wall_time_s_per_run', 'n/a')} | ${t.get('cost_usd', 0) / runs:.4f} |"
        )
    lines.append("\nValues are mean ± standard deviation across runs. Run overlap is the mean Jaccard overlap of "
                 "extracted requirements between pairs of runs.\n")
    for name, c in r["configs"].items():
        lines.append(f"## {name}\n")
        if c["missed_most_often"]:
            lines.append("Ground-truth requirements missed most often: " +
                         ", ".join(f"{gid} ({n}×)" for gid, n in c["missed_most_often"]) + "\n")
        if c["summary"]["errors"]:
            lines.append("Failed runs: " + "; ".join(c["summary"]["errors"]) + "\n")
        if c["observability"]:
            lines.append(trace_markdown(c["observability"]))
    return "\n".join(lines) + "\n"
