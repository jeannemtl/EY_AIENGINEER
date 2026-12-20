"""Steps 11-13: the Architecte agent.

Step 11: the validated requirements are serialised as JSON and injected into its prompt.
Step 12: it designs the approach, with lookup_section, search_rfp and
         find_uncovered_requirements available as tools.
Step 13: its output is validated against the Approach contract, with full coverage of
         the requirements as the stage check (same retry mechanism as step 10).
"""

from __future__ import annotations

from rfp_agent.agent import Agent, AgentSpec
from rfp_agent.config import Config
from rfp_agent.coverage import coverage_feedback, uncovered
from rfp_agent.llm import LLMClient
from rfp_agent.prompts import load_prompt
from rfp_agent.rfp_tools import lookup_section_tool, search_rfp_tool
from rfp_agent.schemas import Approach, Requirements
from rfp_agent.sections import SectionIndex
from rfp_agent.stage import run_stage
from rfp_agent.tools import Tool, ToolRegistry
from rfp_agent.trace import Tracer

NAME = "architecte"


def find_uncovered_requirements_tool(reqs: Requirements) -> Tool:
    return Tool(
        "find_uncovered_requirements",
        "Given the requirement IDs your coverage mapping includes, return the IDs still uncovered and any "
        "IDs that do not exist.",
        {"type": "object",
         "properties": {"requirement_ids": {"type": "array", "items": {"type": "string"}}},
         "required": ["requirement_ids"]},
        lambda requirement_ids: uncovered(requirement_ids, reqs),
    )


def build_architecte(client: LLMClient, tracer: Tracer, cfg: Config, index: SectionIndex, reqs: Requirements) -> Agent:
    prompt, version = load_prompt(NAME, cfg.paths.prompts)
    tools = ToolRegistry([lookup_section_tool(index), search_rfp_tool(index), find_uncovered_requirements_tool(reqs)])
    return Agent(AgentSpec(NAME, prompt, version, tools, Approach.model_json_schema()), client, tracer, cfg.loop)


def run_architecte(client: LLMClient, tracer: Tracer, cfg: Config, index: SectionIndex, reqs: Requirements) -> Approach:
    agent = build_architecte(client, tracer, cfg, index, reqs)
    message = "Design the solution approach for these requirements.\n\n" + reqs.model_dump_json(indent=2)
    result = run_stage(agent, message, Approach, cfg.validation.max_retries,
                       check=lambda a: coverage_feedback(a, reqs))
    if result.unresolved:
        tracer.event(agent=NAME, event="coverage_incomplete", detail=result.unresolved)
    tracer.event(agent=NAME, event="stage_done", attempts=result.attempts,
                 components=len(result.output.components), mapped=len(result.output.coverage))
    return result.output
