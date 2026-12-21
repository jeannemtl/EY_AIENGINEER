"""Steps 14-16: the Critique agent.

Step 14: the requirements and approach are serialised together into its prompt.
Step 15: it produces ranked risks with mitigations (each citing requirement or component
         IDs), fragile assumptions, open questions and blocking gaps, with lookup_section,
         search_rfp, check_coverage and validate_risks as tools.
Step 16: its output is validated against the Risks contract, with "every cited ID
         exists" as the stage check.
"""

from __future__ import annotations

import json

from pydantic import ValidationError

from rfp_agent.agent import Agent, AgentSpec
from rfp_agent.config import Config
from rfp_agent.coverage import coverage_report, risk_reference_feedback
from rfp_agent.llm import LLMClient
from rfp_agent.prompts import load_prompt
from rfp_agent.rfp_tools import lookup_section_tool, search_rfp_tool
from rfp_agent.schemas import Approach, Requirements, Risks
from rfp_agent.sections import SectionIndex
from rfp_agent.stage import run_stage
from rfp_agent.tools import Tool, ToolRegistry
from rfp_agent.trace import Tracer

NAME = "critique"


def check_coverage_tool(approach: Approach, reqs: Requirements) -> Tool:
    return Tool(
        "check_coverage",
        "Report uncovered requirements, components that cover no requirement, and 'must' requirements that "
        "rest on a single component.",
        {"type": "object", "properties": {}},
        lambda: coverage_report(approach, reqs),
    )


def validate_risks_tool(approach: Approach, reqs: Requirements) -> Tool:
    def validate_risks(draft: dict) -> str:
        try:
            risks = Risks.model_validate(draft)
        except ValidationError as e:
            return "SCHEMA ERRORS:\n" + "\n".join(
                f"- {'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in e.errors()[:20])
        return risk_reference_feedback(risks, reqs, approach) or "Valid: every cited ID exists."

    return Tool(
        "validate_risks",
        "Check a draft risks JSON: schema errors and cited requirement or component IDs that do not exist.",
        {"type": "object", "properties": {"draft": {"type": "object"}}, "required": ["draft"]},
        validate_risks,
    )


def build_critique(client: LLMClient, tracer: Tracer, cfg: Config, index: SectionIndex,
                   reqs: Requirements, approach: Approach) -> Agent:
    prompt, version = load_prompt(NAME, cfg.paths.prompts)
    tools = ToolRegistry([lookup_section_tool(index), search_rfp_tool(index),
                          check_coverage_tool(approach, reqs), validate_risks_tool(approach, reqs)])
    return Agent(AgentSpec(NAME, prompt, version, tools, Risks.model_json_schema(), check_tool="validate_risks"), client, tracer, cfg.loop)


def run_critique(client: LLMClient, tracer: Tracer, cfg: Config, index: SectionIndex,
                 reqs: Requirements, approach: Approach) -> Risks:
    agent = build_critique(client, tracer, cfg, index, reqs, approach)
    payload = {"requirements": reqs.model_dump(), "approach": approach.model_dump()}
    message = "Review this approach against the requirements.\n\n" + json.dumps(payload, indent=2)
    result = run_stage(agent, message, Risks, cfg.validation.max_retries,
                       check=lambda r: risk_reference_feedback(r, reqs, approach))
    risks = result.output
    if result.unresolved:
        tracer.event(agent=NAME, event="invalid_references", detail=result.unresolved)
    tracer.event(agent=NAME, event="stage_done", attempts=result.attempts, risks=len(risks.risks),
                 blocking_gaps=len(risks.blocking_gaps))
    return risks
