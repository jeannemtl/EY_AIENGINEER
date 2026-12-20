"""Coverage between requirements and the approach. Used by the Architecte's tool and
stage check (steps 12-13) and by the Critique's check_coverage tool (step 15)."""

from __future__ import annotations

from rfp_agent.schemas import Approach, Requirements, Risks, canonical_id


def uncovered(requirement_ids: list[str], reqs: Requirements) -> dict[str, list[str]]:
    """Which real requirement IDs are missing from a mapping, and which mapped IDs don't exist."""
    real, mapped = reqs.requirement_ids(), {canonical_id(r) for r in requirement_ids}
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


def coverage_report(approach: Approach, reqs: Requirements) -> dict[str, list[str]]:
    """The Critique's check_coverage tool: hard facts about weak spots in the approach."""
    mapped = {e.requirement_id: e.component_ids for e in approach.coverage}
    used = {c for ids in mapped.values() for c in ids}
    return {
        "uncovered_requirements": [r for r in reqs.requirement_ids() if r not in mapped],
        "components_covering_nothing": [c.id for c in approach.components if c.id not in used],
        "must_haves_on_single_component": [
            r.id for r in reqs.all_requirements() if r.priority == "must" and len(mapped.get(r.id, [])) == 1
        ],
    }


def risk_reference_feedback(risks: Risks, reqs: Requirements, approach: Approach) -> str | None:
    """Every requirement or component a risk or gap cites must exist. None when all do."""
    real_reqs, real_comps = set(reqs.requirement_ids()), {c.id for c in approach.components}
    problems = []
    for r in risks.risks:
        bad = [i for i in r.requirement_ids if i not in real_reqs] + [i for i in r.component_ids if i not in real_comps]
        if bad:
            problems.append(f"{r.id} cites IDs that do not exist: {bad}")
    for n, g in enumerate(risks.blocking_gaps, start=1):
        bad = [i for i in g.requirement_ids if i not in real_reqs]
        if bad:
            problems.append(f"blocking gap {n} cites requirement IDs that do not exist: {bad}")
    return "\n".join(problems) or None
