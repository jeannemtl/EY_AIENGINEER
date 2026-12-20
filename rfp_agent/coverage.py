"""Coverage between requirements and the approach. Used by the Architecte's tool and
stage check (steps 12-13) and by the Critique's check_coverage tool (step 15)."""

from __future__ import annotations

from rfp_agent.schemas import Approach, Requirements


def uncovered(requirement_ids: list[str], reqs: Requirements) -> dict[str, list[str]]:
    """Which real requirement IDs are missing from a mapping, and which mapped IDs don't exist."""
    real, mapped = reqs.requirement_ids(), set(requirement_ids)
    return {"uncovered": [r for r in real if r not in mapped],
            "unknown": sorted(mapped - set(real))}


def coverage_feedback(approach: Approach, reqs: Requirements) -> str | None:
    """Stage check for the Architecte: None when every requirement is mapped and no ID is invented."""
    gaps = uncovered([e.requirement_id for e in approach.coverage], reqs)
    problems = []
    if gaps["uncovered"]:
        problems.append(f"These requirements are not mapped to any component: {gaps['uncovered']}")
    if gaps["unknown"]:
        problems.append(f"These requirement IDs do not exist; remove them: {gaps['unknown']}")
    return "\n".join(problems) or None
