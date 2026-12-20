"""Step 24: every claim in the final summary traces to a source section of the RFP.

The chains are:
  requirement -> its anchor in a section of the RFP
  component   -> the requirements it covers (coverage mapping) -> their anchors
  risk        -> the requirement IDs it cites -> their anchors
              -> the component IDs it cites -> their requirements -> anchors

check() reports, for a summary, which claims break a chain; explain() prints the chain
for one claim, e.g. `rfp-agent explain outputs/runs/<run_id> R-02`.
"""

from __future__ import annotations

from typing import Any

from rfp_agent.grounding import check_grounding
from rfp_agent.merge import Summary
from rfp_agent.sections import SectionIndex


def check(summary: Summary, index: SectionIndex) -> dict[str, Any]:
    reqs, approach, risks = summary.requirements, summary.approach, summary.risks
    grounded = set(reqs.requirement_ids()) - set(check_grounding(reqs, index).ungrounded_ids)
    covers: dict[str, list[str]] = {}
    for e in approach.coverage:
        for c in e.component_ids:
            covers.setdefault(c, []).append(e.requirement_id)

    def component_ok(cid: str) -> bool:
        return any(r in grounded for r in covers.get(cid, []))

    broken = {
        "requirements": sorted(set(reqs.requirement_ids()) - grounded),
        "components": [c.id for c in approach.components if not component_ok(c.id)],
        "risks": [r.id for r in risks.risks
                  if not (any(i in grounded for i in r.requirement_ids) or any(component_ok(c) for c in r.component_ids))],
    }
    total = len(reqs.requirement_ids()) + len(approach.components) + len(risks.risks)
    n_broken = sum(len(v) for v in broken.values())
    return {"claims": total, "traceable": total - n_broken,
            "traceable_share": round((total - n_broken) / total, 3) if total else 1.0, "broken": broken}


def explain(summary: Summary, claim_id: str) -> str:
    reqs, approach = summary.requirements, summary.approach
    by_req = reqs.by_id()
    comp = {c.id: c for c in approach.components}
    covers: dict[str, list[str]] = {}
    for e in approach.coverage:
        for c in e.component_ids:
            covers.setdefault(c, []).append(e.requirement_id)

    def req_line(rid: str, indent: str) -> str:
        r = by_req.get(rid)
        return f'{indent}{rid}: {r.statement}\n{indent}  <- RFP §{r.source_section}: "{r.anchor}"' if r \
            else f"{indent}{rid}: (unknown requirement)"

    def comp_lines(cid: str, indent: str) -> list[str]:
        c = comp.get(cid)
        head = f"{indent}{cid} {c.name}: {c.purpose}" if c else f"{indent}{cid}: (unknown component)"
        return [head] + [req_line(r, indent + "  covers ") for r in covers.get(cid, [])]

    if claim_id in by_req:
        return req_line(claim_id, "")
    if claim_id in comp:
        return "\n".join(comp_lines(claim_id, ""))
    risk = next((r for r in summary.risks.risks if r.id == claim_id), None)
    if risk:
        lines = [f"{risk.id} {risk.title} ({risk.severity} severity, {risk.likelihood} likelihood)"]
        lines += [req_line(r, "  concerns ") for r in risk.requirement_ids]
        for c in risk.component_ids:
            lines += comp_lines(c, "  concerns ")
        return "\n".join(lines)
    return f"No requirement, component or risk with ID {claim_id}"
