"""Step 21a: the configurations compared by the harness, including two baselines.

- full:          the complete pipeline (three agents, tools, retries, revision round).
- no_tools:      the same pipeline with tools turned off (loop.tools_enabled = false).
                 Isolates what the tools add.
- single_prompt: one prompt, no agents and no tools: the model writes the whole summary
                 in one answer (same schema validation and retries, for a fair comparison).
                 Isolates what the multi-agent design adds.
Each run writes the same outputs (summary.json, trace.jsonl) so all three are scored the
same way.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from pydantic import BaseModel

from rfp_agent.agent import Agent, AgentSpec
from rfp_agent.config import Config
from rfp_agent.extracteur import render_rfp
from rfp_agent.llm import LLMClient
from rfp_agent.loader import load_rfp
from rfp_agent.merge import Summary, counts, merge, to_markdown
from rfp_agent.pipeline import run_pipeline
from rfp_agent.prompts import load_prompt
from rfp_agent.schemas import Approach, Requirements, Risks
from rfp_agent.sections import parse_sections
from rfp_agent.stage import run_stage
from rfp_agent.tools import ToolRegistry
from rfp_agent.trace import Tracer, new_run_id


class SinglePromptOutput(BaseModel):
    requirements: Requirements
    approach: Approach
    risks: Risks


def run_single_prompt(cfg: Config, client: LLMClient, out_root: str | None = None) -> tuple[Summary, Path]:
    run_id = new_run_id()
    run_dir = Path(out_root or cfg.paths.outputs) / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    index = parse_sections(load_rfp(cfg.paths.input))
    prompt, version = load_prompt("baseline", cfg.paths.prompts)
    with Tracer(run_dir / "trace.jsonl", run_id, client.model, cfg.pricing) as tracer:
        tracer.event(agent="pipeline", event="run_start", source=cfg.paths.input, config="single_prompt")
        agent = Agent(AgentSpec("single_prompt", prompt, version, ToolRegistry(),
                                SinglePromptOutput.model_json_schema()), client, tracer, cfg.loop)
        out = run_stage(agent, render_rfp(index), SinglePromptOutput, cfg.validation.max_retries).output
        summary = merge(run_id, client.model, {"baseline": version}, cfg.paths.input, 0,
                        out.requirements, out.approach, out.risks)
        (run_dir / "summary.json").write_text(summary.model_dump_json(indent=2))
        (run_dir / "summary.md").write_text(to_markdown(summary))
        tracer.event(agent="pipeline", event="run_end", **counts(summary))
    return summary, run_dir


def configurations(cfg: Config, client: LLMClient, out_root: str) -> dict[str, Callable[[], Summary]]:
    """Name -> a function that runs that configuration once and returns its summary."""
    no_tools = cfg.override("loop", tools_enabled=False)
    return {
        "full": lambda: run_pipeline(cfg, client=client, out_root=out_root)[0],
        "no_tools": lambda: run_pipeline(no_tools, client=client, out_root=out_root)[0],
        "single_prompt": lambda: run_single_prompt(cfg, client, out_root)[0],
    }
