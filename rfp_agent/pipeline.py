"""The pipeline: runs the three agents in order and writes the outputs.

run_pipeline() covers steps 1-18 end to end: load and index the RFP, open the trace,
extract, design and review (with the step 15a revision round), merge (step 17) and write
summary.json, summary.md, the trace and the config used to outputs/runs/<run_id>/ (step 18).

Step 15a: if the Critique lists blocking gaps, they go back to the Architecte for a
revision, at most cfg.revision.max_rounds times (1 by default). The revised approach is
validated (step 13) and reviewed again (steps 14-16). Each round is traced. Gaps still
open after the last round stay in the output, visible to the reader.
"""

from __future__ import annotations

import json
from pathlib import Path

from rfp_agent.architecte import run_architecte
from rfp_agent.config import Config
from rfp_agent.critique import run_critique
from rfp_agent.extracteur import run_extracteur
from rfp_agent.llm import LLMClient, make_client
from rfp_agent.loader import load_rfp
from rfp_agent.merge import Summary, counts, merge, to_markdown
from rfp_agent.prompts import load_prompt
from rfp_agent.schemas import Approach, Requirements, Risks
from rfp_agent.sections import SectionIndex, parse_sections
from rfp_agent.trace import Stopwatch, Tracer, new_run_id


def design_and_review(
    client: LLMClient, tracer: Tracer, cfg: Config, index: SectionIndex, reqs: Requirements
) -> tuple[Approach, Risks, int]:
    """Architecte then Critique, plus up to max_rounds revision rounds. Returns (approach, risks, rounds)."""
    approach = run_architecte(client, tracer, cfg, index, reqs)
    risks = run_critique(client, tracer, cfg, index, reqs, approach)
    rounds = 0
    while risks.blocking_gaps and rounds < cfg.revision.max_rounds:
        rounds += 1
        tracer.event(agent="pipeline", event="revision_round", round=rounds,
                     blocking_gaps=[g.description for g in risks.blocking_gaps])
        approach = run_architecte(client, tracer, cfg, index, reqs, revise=(approach, risks.blocking_gaps))
        risks = run_critique(client, tracer, cfg, index, reqs, approach)
    if risks.blocking_gaps:
        tracer.event(agent="pipeline", event="gaps_unresolved", rounds=rounds, count=len(risks.blocking_gaps))
    return approach, risks, rounds


CHARS_PER_TOKEN = 4  # rough, conservative for English
CONTEXT_SHARE = 0.5  # the RFP may use at most half the window; prompts, tools and answers need the rest


def check_context(text: str, num_ctx: int) -> None:
    """Fail fast if the RFP is too long for the configured window, instead of letting Ollama truncate it."""
    estimated = len(text) // CHARS_PER_TOKEN
    if estimated > num_ctx * CONTEXT_SHARE:
        raise ValueError(
            f"The RFP is about {estimated} tokens, more than half of model.num_ctx ({num_ctx}). "
            f"Ollama would silently cut the input. Raise num_ctx in config.toml to at least {estimated * 2}."
        )


def run_pipeline(cfg: Config, client: LLMClient | None = None, input_path: str | None = None,
                 out_root: str | None = None) -> tuple[Summary, Path]:
    """Run the whole pipeline once. Returns the summary and the run's output folder."""
    source = input_path or cfg.paths.input
    client = client or make_client(cfg.model)
    run_id = new_run_id()
    run_dir = Path(out_root or cfg.paths.outputs) / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config.json").write_text(json.dumps(cfg.to_dict(), indent=2))

    text = load_rfp(source)
    check_context(text, cfg.model.num_ctx)
    index = parse_sections(text)
    versions = {n: load_prompt(n, cfg.paths.prompts)[1] for n in ("extracteur", "architecte", "critique")}
    debug_path = run_dir / "messages.jsonl" if cfg.trace.debug else None
    with Tracer(run_dir / "trace.jsonl", run_id, client.model, cfg.pricing, debug_path) as tracer, Stopwatch() as sw:
        tracer.event(agent="pipeline", event="run_start", source=source, sections=len(index.ids()),
                     prompt_versions=versions)
        try:
            reqs = run_extracteur(client, tracer, cfg, index)
            approach, risks, rounds = design_and_review(client, tracer, cfg, index, reqs)
        except Exception as e:
            tracer.event(agent="pipeline", event="run_failed", error=f"{type(e).__name__}: {e}")
            raise
        summary = merge(run_id, client.model, versions, source, rounds, reqs, approach, risks)
        (run_dir / "summary.json").write_text(summary.model_dump_json(indent=2))
        (run_dir / "summary.md").write_text(to_markdown(summary))
        tracer.event(agent="pipeline", event="run_end", **counts(summary))
    return summary, run_dir
