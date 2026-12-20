"""Step 20: score one run's summary against the ground truth.

- recall: share of ground-truth requirements matched by an extracted requirement.
- precision (grounded): share of extracted requirements whose anchor is found word for
  word in the cited RFP section, i.e. that actually exist in the RFP (the step 9a check).
- precision (vs ground truth): share of extracted requirements matched to a ground-truth
  item. Stricter: a real but unlisted requirement counts against it, so read the two
  precisions together.
- traceable share (step 24): share of requirements, components and risks whose chain
  back to an RFP anchor is intact.
- schema validity: the summary parsed against the contracts (always true for a summary
  that loads; across repeated runs, step 21 reports the share of runs that produced one).
LLM-as-judge quality scores are added in step 20a.
"""

from __future__ import annotations

from typing import Any

from eval.data import GroundTruth
from eval.matching import EmbedFn, JudgeFn, match_requirements
from rfp_agent.grounding import check_grounding
from rfp_agent.loader import load_rfp
from rfp_agent.merge import Summary
from rfp_agent.sections import parse_sections
from rfp_agent.traceability import check as traceability_check


def score_summary(
    summary: Summary,
    gt: GroundTruth,
    embed: EmbedFn,
    match_threshold: float,
    borderline_threshold: float,
    judge: JudgeFn | None = None,
) -> dict[str, Any]:
    reqs = summary.requirements
    extracted = {r.id: r.statement for r in reqs.all_requirements()}
    truth = {r.id: r.statement for r in gt.requirements}
    matches = match_requirements(extracted, truth, embed, match_threshold, borderline_threshold, judge)

    index = parse_sections(load_rfp(gt.rfp))
    grounding = check_grounding(reqs, index)
    ungrounded = set(grounding.ungrounded_ids)
    n_ext, n_gt = len(extracted), len(truth)
    matched_truth = {m.truth_id for m in matches}

    by_category = {}
    for cat in ("functional", "technical", "implicit"):
        ids = [r.id for r in gt.requirements if r.category == cat]
        by_category[cat] = round(sum(i in matched_truth for i in ids) / len(ids), 3) if ids else None

    return {
        "run_id": summary.run_id,
        "schema_valid": True,
        "extracted": n_ext,
        "ground_truth": n_gt,
        "matched": len(matches),
        "recall": round(len(matches) / n_gt, 3),
        "recall_by_category": by_category,
        "precision_grounded": round(sum(i not in ungrounded for i in extracted) / n_ext, 3) if n_ext else 0.0,
        "precision_vs_ground_truth": round(len(matches) / n_ext, 3) if n_ext else 0.0,
        "traceable_share": traceability_check(summary, index)["traceable_share"],
        "matched_by_judge": sum(m.decided_by == "judge" for m in matches),
        "missed": sorted(set(truth) - matched_truth),
        "unmatched_extracted": sorted(set(extracted) - {m.extracted_id for m in matches}),
        "matches": [m.__dict__ for m in matches],
    }
