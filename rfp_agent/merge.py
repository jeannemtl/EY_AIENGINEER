"""Step 17: merge the three validated outputs into the final solution summary.

Ordinary Python, never seen by an LLM: nothing can be added, dropped or reworded here.
The only transformation is ordering risks by severity x likelihood. A Markdown rendering
of the same data is written next to summary.json for human readers.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from rfp_agent.schemas import Approach, Requirements, Risks


class Summary(BaseModel):
    run_id: str
    model: str
    prompt_versions: dict[str, str]
    source: str
    revision_rounds: int
    requirements: Requirements
    approach: Approach
    risks: Risks


def merge(run_id: str, model: str, prompt_versions: dict[str, str], source: str, revision_rounds: int,
          reqs: Requirements, approach: Approach, risks: Risks) -> Summary:
    ranked = risks.model_copy(update={"risks": risks.ranked()})
    return Summary(run_id=run_id, model=model, prompt_versions=prompt_versions, source=source,
                   revision_rounds=revision_rounds, requirements=reqs, approach=approach, risks=ranked)


def to_markdown(s: Summary) -> str:
    r, a, k = s.requirements, s.approach, s.risks
    comp_names = {c.id: c.name for c in a.components}
    out: list[str] = [f"# Solution summary\n\nSource: `{s.source}` · run `{s.run_id}` · model `{s.model}`\n"]

    out.append("## Requirements\n")
    for title, items in (("Functional", r.functional), ("Technical", r.technical), ("Implicit", r.implicit)):
        if items:
            out.append(f"### {title}\n")
            out += [f"- **{q.id}** ({q.priority}, §{q.source_section}) {q.statement}" for q in items]
            out.append("")
    if r.ambiguities:
        out.append("### Ambiguities\n")
        out += [f"- **{q.id}** (§{q.source_section}) {q.description} *Question:* {q.question}" for q in r.ambiguities]
        out.append("")

    out.append("## Approach\n\n" + a.overview + "\n\n### Components\n")
    out += [f"- **{c.id} {c.name}**: {c.purpose}" for c in a.components]
    out.append("\n### Coverage\n\n| Requirement | Components | How |\n|---|---|---|")
    out += [f"| {e.requirement_id} | {', '.join(comp_names.get(c, c) for c in e.component_ids)} | {e.how} |"
            for e in a.coverage]

    out.append("\n## Risks\n\n| ID | Risk | Severity | Likelihood | Mitigation | Concerns |\n|---|---|---|---|---|---|")
    out += [f"| {x.id} | {x.title} | {x.severity} | {x.likelihood} | {x.mitigation} | "
            f"{', '.join(x.requirement_ids + x.component_ids)} |" for x in k.risks]
    for title, items in (("Assumptions", k.assumptions), ("Open questions for the client", k.open_questions)):
        if items:
            out.append(f"\n### {title}\n")
            out += [f"- {i}" for i in items]
    if k.blocking_gaps:
        out.append(f"\n### Unresolved blocking gaps (after {s.revision_rounds} revision round(s))\n")
        out += [f"- {g.description} ({', '.join(g.requirement_ids)})" for g in k.blocking_gaps]
    return "\n".join(out) + "\n"


def counts(s: Summary) -> dict[str, Any]:
    return {"requirements": len(s.requirements.all_requirements()), "ambiguities": len(s.requirements.ambiguities),
            "components": len(s.approach.components), "risks": len(s.risks.risks),
            "blocking_gaps": len(s.risks.blocking_gaps), "revision_rounds": s.revision_rounds}
