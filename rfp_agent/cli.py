"""Command line entry point: `rfp-agent run | eval | calibrate | trace | explain` (or `python -m rfp_agent ...`)."""

from __future__ import annotations

import argparse
import sys

from rfp_agent.config import load_config
from rfp_agent.llm import LLMError
from rfp_agent.merge import counts
from rfp_agent.pipeline import run_pipeline
from rfp_agent.stage import StageFailed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rfp-agent", description="Turn an RFP brief into a solution summary.")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run the pipeline once")
    run.add_argument("--config", default="config.toml")
    run.add_argument("--input", help="RFP file (default: paths.input in the config)")
    run.add_argument("--debug", action="store_true", help="also save full prompts and responses (messages.jsonl)")
    tr = sub.add_parser("trace", help="token, latency and cost tables from one or more runs")
    tr.add_argument("runs", nargs="+", help="run folders or trace.jsonl files")
    ev = sub.add_parser("eval", help="run the evaluation harness and write a report")
    ev.add_argument("--config", default="config.toml")
    ev.add_argument("--runs", type=int, default=3, help="runs per configuration (default 3)")
    ev.add_argument("--configs", default="full,no_tools,single_prompt", help="comma-separated configurations")
    ev.add_argument("--ground-truth", default="eval/ground_truth.json",
                    help="answer key to score against; the RFP it names is the one evaluated")
    ev.add_argument("--no-judge", action="store_true", help="skip LLM-as-judge scoring and borderline matching")
    cal = sub.add_parser("calibrate", help="compare the judge with your hand scores")
    cal.add_argument("--config", default="config.toml")
    cal.add_argument("--hand-scores", default="eval/calibration/hand_scores.json")
    ex = sub.add_parser("explain", help="show how a claim in a summary traces back to the RFP")
    ex.add_argument("run", help="run folder")
    ex.add_argument("claim_id", help="e.g. FR-03, C-02 or R-01")
    args = parser.parse_args(argv)

    if args.command == "explain":
        from eval.data import load_summary
        from rfp_agent.traceability import explain

        print(explain(load_summary(args.run), args.claim_id))
        return 0
    if args.command == "eval":
        from eval.harness import run_harness

        out = run_harness(load_config(args.config), n_runs=args.runs,
                          config_names=tuple(args.configs.split(",")), use_judge=not args.no_judge,
                          ground_truth_path=args.ground_truth)
        print(f"Report: {out / 'report.md'}")
        return 0
    if args.command == "calibrate":
        import json as _json

        from eval.judge import calibrate
        from rfp_agent.llm import OllamaClient

        c = load_config(args.config)
        result = calibrate(OllamaClient(c.model, model=c.judge.name, temperature=c.judge.temperature),
                           args.hand_scores, c.paths.prompts)
        print(_json.dumps(result["agreement"], indent=2))
        return 0
    if args.command == "trace":
        from eval.trace_stats import aggregate_paths, to_markdown

        print(to_markdown(aggregate_paths(args.runs)))
        return 0

    cfg = load_config(args.config)
    if args.debug:
        cfg = cfg.override("trace", debug=True)
    try:
        summary, run_dir = run_pipeline(cfg, input_path=args.input)
    except (LLMError, StageFailed, ValueError) as e:
        print(f"Run failed: {e}", file=sys.stderr)
        return 1
    print(f"Run {summary.run_id} complete: {counts(summary)}")
    print(f"Outputs in {run_dir}/ (summary.json, summary.md, trace.jsonl)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
