"""Steps 6, 7, 9 and 10 wired together: the Extracteur agent.

It receives the full RFP (with section IDs) and three tools: search_rfp, lookup_section
and validate_requirements. It decides at runtime which to call. Its output is validated
against the Requirements contract with the anchor check as the stage's extra check. If
some items are still ungrounded after the last retry, they are dropped and logged.
"""

from __future__ import annotations

from rfp_agent.agent import Agent, AgentSpec
from rfp_agent.config import Config
from rfp_agent.grounding import GroundingReport, check_grounding
from rfp_agent.llm import LLMClient
from rfp_agent.prompts import load_prompt
from rfp_agent.rfp_tools import lookup_section_tool, search_rfp_tool, validate_requirements_tool
from rfp_agent.schemas import Requirements
from rfp_agent.sections import SectionIndex
from rfp_agent.stage import run_stage
from rfp_agent.tools import ToolRegistry
from rfp_agent.trace import Tracer

NAME = "extracteur"


def render_rfp(index: SectionIndex) -> str:
    return "\n\n".join(f"[{s.id}] {s.title}\n{s.text}" for s in index.sections.values())


def build_extracteur(client: LLMClient, tracer: Tracer, cfg: Config, index: SectionIndex) -> Agent:
    prompt, version = load_prompt(NAME, cfg.paths.prompts)
    tools = ToolRegistry([search_rfp_tool(index), lookup_section_tool(index), validate_requirements_tool(index)])
    spec = AgentSpec(NAME, prompt, version, tools, Requirements.model_json_schema(),
                     check_tool="validate_requirements")
    return Agent(spec, client, tracer, cfg.loop)


def drop_ungrounded(reqs: Requirements, report: GroundingReport) -> Requirements:
    bad = set(report.ungrounded_ids)
    data = reqs.model_dump()
    for key in ("functional", "technical", "implicit", "ambiguities"):
        data[key] = [item for item in data[key] if item["id"] not in bad]
    return Requirements.model_validate(data)


def run_extracteur(client: LLMClient, tracer: Tracer, cfg: Config, index: SectionIndex) -> Requirements:
    agent = build_extracteur(client, tracer, cfg, index)

    def anchors_ok(reqs: Requirements) -> str | None:
        report = check_grounding(reqs, index)
        return None if report.ok else report.feedback()

    message = "Extract the requirements from this RFP.\n\n" + render_rfp(index)
    result = run_stage(agent, message, Requirements, cfg.validation.max_retries, check=anchors_ok)
    reqs = result.output
    report = check_grounding(reqs, index)
    if not report.ok:
        tracer.event(agent=NAME, event="dropped_ungrounded", ids=report.ungrounded_ids)
        reqs = drop_ungrounded(reqs, report)
    tracer.event(agent=NAME, event="stage_done", attempts=result.attempts,
                 requirements=len(reqs.all_requirements()), ambiguities=len(reqs.ambiguities),
                 uncovered_obligations=len(report.uncovered_obligations))
    return reqs
