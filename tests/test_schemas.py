import pytest
from pydantic import ValidationError

from rfp_agent.schemas import Requirements


def _req(id, section="3.2", **kw):
    return {"id": id, "statement": "The solution must extract the policy number.", "priority": "must",
            "source_section": section, "anchor": "extract policy number, claimant name", **kw}


def _doc(**overrides):
    doc = {
        "functional": [_req("FR-01")],
        "technical": [_req("TR-01", "4.2")],
        "implicit": [_req("IR-01", "6.1", rationale="Parallel running implies dual-entry reconciliation.")],
        "ambiguities": [{"id": "AMB-01", "description": "Complexity classes are never defined.",
                         "source_section": "3.3", "anchor": "and by complexity",
                         "question": "Which complexity tiers do you use today?"}],
    }
    doc.update(overrides)
    return doc


def test_valid_document_parses_and_exposes_ids():
    r = Requirements.model_validate(_doc())
    assert r.requirement_ids() == ["FR-01", "TR-01", "IR-01"]
    assert r.by_id()["TR-01"].source_section == "4.2"


@pytest.mark.parametrize(
    "overrides,fragment",
    [
        ({"functional": []}, "at least 1"),
        ({"technical": [_req("FR-02")]}, "should start with TR-"),
        ({"implicit": [_req("IR-01")]}, "needs a rationale"),
        ({"technical": [_req("TR-01"), _req("TR-01")]}, "duplicate IDs"),
        ({"functional": [_req("REQ-1")]}, "pattern"),
        ({"functional": [_req("FR-01", priority="critical")]}, "priority"),
        ({"functional": [_req("FR-01", anchor="short")]}, "anchor"),
        ({"functional": [_req("FR-01", confidence=0.9)]}, "Extra inputs"),
    ],
)
def test_contract_violations_are_rejected_with_readable_errors(overrides, fragment):
    with pytest.raises(ValidationError) as e:
        Requirements.model_validate(_doc(**overrides))
    assert fragment in str(e.value)


def test_json_schema_is_available_for_constrained_decoding():
    schema = Requirements.model_json_schema()
    assert set(schema["required"]) == {"functional", "technical", "implicit", "ambiguities"}
    assert "Requirement" in schema["$defs"]


def test_long_prose_is_trimmed_but_long_anchor_still_fails():
    import pytest
    from pydantic import ValidationError
    from rfp_agent.schemas import Requirement
    base = {"id": "IR-01", "statement": "The system must log every decision.", "priority": "must",
            "source_section": "2.1", "anchor": "Every decision must be logged."}
    r = Requirement.model_validate({**base, "rationale": "x" * 350})
    assert len(r.rationale) == 300 and r.rationale.endswith("...")
    with pytest.raises(ValidationError):
        Requirement.model_validate({**base, "anchor": "y" * 350})


def test_empty_coverage_is_filled_from_named_component_or_dropped():
    from rfp_agent.schemas import Approach
    approach = Approach.model_validate({
        "overview": "A claims intake platform with extraction, validation and human review built in." * 1,
        "components": [{"id": "C-01", "name": "Policy Validation Service", "purpose": "Checks policies in the core system."},
                       {"id": "C-02", "name": "Review Queue", "purpose": "Routes low-confidence claims to staff."}],
        "coverage": [
            {"requirement_id": "FR-14", "component_ids": [], "how": "The Policy Validation Service looks up the policy."},
            {"requirement_id": "FR-15", "component_ids": [], "how": "Handled by something not defined here."},
            {"requirement_id": "FR-16", "component_ids": ["C-02"], "how": "Staff review flagged claims in the queue."},
        ],
    })
    assert [(e.requirement_id, e.component_ids) for e in approach.coverage] == [("FR-14", ["C-01"]), ("FR-16", ["C-02"])]
