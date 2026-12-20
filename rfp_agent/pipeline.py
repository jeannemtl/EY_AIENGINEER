"""The pipeline: runs the three agents in order.

Step 15a: if the Critique lists blocking gaps, they go back to the Architecte for a
revision, at most cfg.revision.max_rounds times (1 by default). The revised approach is
validated (step 13) and reviewed again (steps 14-16). Each round is traced. Gaps still
open after the last round stay in the output, visible to the reader.
"""

from __future__ import annotations

from rfp_agent.architecte import run_architecte
from rfp_agent.config import Config
from rfp_agent.critique import run_critique
from rfp_agent.llm import LLMClient
from rfp_agent.schemas import Approach, Requirements, Risks
from rfp_agent.sections import SectionIndex
from rfp_agent.trace import Tracer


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
