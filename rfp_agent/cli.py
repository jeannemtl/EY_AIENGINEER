"""Command line entry point: `rfp-agent run` / `rfp-agent trace` (or `python -m rfp_agent ...`)."""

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
    args = parser.parse_args(argv)

    if args.command == "trace":
        from eval.trace_stats import aggregate_paths, to_markdown

        print(to_markdown(aggregate_paths(args.runs)))
        return 0

    cfg = load_config(args.config)
    if args.debug:
        cfg = cfg.override("trace", debug=True)
    try:
        summary, run_dir = run_pipeline(cfg, input_path=args.input)
    except (LLMError, StageFailed) as e:
        print(f"Run failed: {e}", file=sys.stderr)
        return 1
    print(f"Run {summary.run_id} complete: {counts(summary)}")
    print(f"Outputs in {run_dir}/ (summary.json, summary.md, trace.jsonl)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
