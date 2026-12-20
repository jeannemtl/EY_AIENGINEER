from eval.data import load_ground_truth
from eval.matching import cosine, lexical_embed, match_requirements
from eval.metrics import score_summary
from rfp_agent.merge import merge
from rfp_agent.schemas import Approach, Requirements, Risks

GT = load_ground_truth()


def test_cosine_and_lexical_embed():
    a, b, c = lexical_embed(["encrypt data at rest", "data encrypted at rest", "support SSO login"])
    assert cosine(a, b) > cosine(a, c)
    assert cosine([0, 0], [1, 1]) == 0.0


def _fixed_embed(table):
    return lambda texts: [table[t] for t in texts]


def test_matching_is_one_to_one_and_uses_judge_only_for_borderline():
    emb = _fixed_embed({"e1": [1, 0], "e2": [0.95, 0.31], "t1": [1, 0], "t2": [0.7, 0.71]})
    asked = []

    def judge(e, t):
        asked.append((e, t))
        return True

    matches = match_requirements({"E1": "e1", "E2": "e2"}, {"T1": "t1", "T2": "t2"}, emb, 0.9, 0.6, judge)
    assert [(m.extracted_id, m.truth_id, m.decided_by) for m in matches] == [("E1", "T1", "embedding"),
                                                                             ("E2", "T2", "judge")]
    assert asked == [("e2", "t2")]  # E1-T1 was clear; E2-T1 was skipped because T1 was taken
    assert match_requirements({"E1": "e1", "E2": "e2"}, {"T1": "t1", "T2": "t2"}, emb, 0.9, 0.6) == matches[:1]


def _summary(reqs):
    approach = Approach.model_validate({
        "overview": "An intake pipeline on Azure Canada with OCR, extraction and a review workstation.",
        "components": [{"id": "C-01", "name": "Platform", "purpose": "Does everything for this test."}],
        "coverage": [{"requirement_id": r["id"], "component_ids": ["C-01"], "how": "Handled by the platform."}
                     for r in reqs]})
    risks = Risks.model_validate({"risks": [{"id": "R-01", "title": "Risk", "description": "Something may fail.",
                                             "severity": "low", "likelihood": "low", "mitigation": "Monitor it closely.",
                                             "requirement_ids": [reqs[0]["id"]], "component_ids": []}],
                                  "assumptions": [], "open_questions": [], "blocking_gaps": []})
    r = Requirements.model_validate({"functional": reqs, "technical": [], "implicit": [], "ambiguities": []})
    return merge("run1", "m", {}, "inputs/rfp_brief.md", 0, r, approach, risks)


def test_score_summary_recall_and_two_precisions():
    gt_f08 = next(r for r in GT.requirements if r.id == "GT-F08")  # confidence score per field
    reqs = [
        {"id": "FR-01", "statement": gt_f08.statement, "priority": "must", "source_section": "3.2",
         "anchor": gt_f08.anchor},
        {"id": "FR-02", "statement": "Provide a mobile app for policyholders to photograph damage.", "priority": "may",
         "source_section": "3.2", "anchor": "invented anchor text here"},
    ]
    m = score_summary(_summary(reqs), GT, lexical_embed, 0.8, 0.65)
    assert m["matched"] == 1 and m["missed"] and "GT-F08" not in m["missed"]
    assert m["recall"] == round(1 / len(GT.requirements), 3)
    assert m["precision_grounded"] == 0.5 and m["precision_vs_ground_truth"] == 0.5
    assert m["unmatched_extracted"] == ["FR-02"]
    assert m["recall_by_category"]["functional"] > 0 and m["recall_by_category"]["implicit"] == 0
