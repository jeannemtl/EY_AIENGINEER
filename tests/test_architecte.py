import json

import pytest
from pydantic import ValidationError

from rfp_agent.architecte import find_uncovered_requirements_tool, run_architecte
from rfp_agent.config import Config
from rfp_agent.coverage import coverage_feedback
from rfp_agent.llm import LLMResponse, ScriptedClient, ToolCall
from rfp_agent.loader import load_rfp
from rfp_agent.schemas import Approach, Requirements
from rfp_agent.sections import parse_sections
from rfp_agent.trace import Tracer, read_trace

INDEX = parse_sections(load_rfp("inputs/rfp_brief.md"))


def _req(id):
    return {"id": id, "statement": "A requirement statement here.", "priority": "must",
            "source_section": "3.2", "anchor": "Each extracted field must carry a confidence score"}


REQS = Requirements.model_validate({"functional": [_req("FR-01"), _req("FR-02")], "technical": [_req("TR-01")],
                                    "implicit": [], "ambiguities": []})
OVERVIEW = "A cloud-hosted intake pipeline on Azure Canada with OCR, extraction and a review workstation."
COMPONENTS = [{"id": "C-01", "name": "Ingestion", "purpose": "Receives email, portal, fax and post."},
              {"id": "C-02", "name": "Extraction", "purpose": "OCR plus field extraction with confidence."}]


def _approach(*req_ids):
    return {"overview": OVERVIEW, "components": COMPONENTS,
            "coverage": [{"requirement_id": r, "component_ids": ["C-02"], "how": "Handled by the extraction service."}
                         for r in req_ids]}


def test_schema_rejects_unknown_component_and_double_mapping():
    bad = _approach("FR-01")
    bad["coverage"][0]["component_ids"] = ["C-09"]
    with pytest.raises(ValidationError, match="unknown components"):
        Approach.model_validate(bad)
    with pytest.raises(ValidationError, match="more than once"):
        Approach.model_validate(_approach("FR-01", "FR-01"))


def test_coverage_feedback_and_tool():
    assert coverage_feedback(Approach.model_validate(_approach("FR-01", "FR-02", "TR-01")), REQS) is None
    fb = coverage_feedback(Approach.model_validate(_approach("FR-01", "FR-99")), REQS)
    assert "['FR-02', 'TR-01']" in fb and "FR-99" in fb
    assert find_uncovered_requirements_tool(REQS).func(requirement_ids=["FR-01"]) == \
        {"uncovered": ["FR-02", "TR-01"], "unknown": []}


def test_architecte_end_to_end_with_coverage_retry(tmp_path):
    client = ScriptedClient([
        LLMResponse(content="", tool_calls=[ToolCall("find_uncovered_requirements", {"requirement_ids": ["FR-01"]})]),
        LLMResponse(content=json.dumps(_approach("FR-01"))),                    # incomplete coverage
        LLMResponse(content=json.dumps(_approach("FR-01", "FR-02", "TR-01"))),  # fixed on retry
    ])
    tracer = Tracer(tmp_path / "t.jsonl", run_id="r", model="m")
    approach = run_architecte(client, tracer, Config().override("loop", check_nudge=False), INDEX, REQS)
    assert len(approach.coverage) == 3
    first_user = client.requests[0]["messages"][1]["content"]
    assert '"FR-01"' in first_user  # step 11: requirements JSON injected
    assert "not mapped" in client.requests[2]["messages"][-1]["content"]
    events = [r["event"] for r in read_trace(tmp_path / "t.jsonl") if r["type"] == "event"]
    assert events == ["validation_retry", "stage_done"]


def test_canonical_id():
    from rfp_agent.schemas import canonical_id
    assert [canonical_id(x) for x in ["C-010", "C-10", "c10", " C-1 ", "FR-1", "FR-001", "TR-12", "AMB-3"]] == \
        ["C-10", "C-10", "C-10", "C-01", "FR-01", "FR-01", "TR-12", "AMB-03"]
    assert canonical_id("not an id") == "not an id" and canonical_id(5) == 5


def test_inconsistent_id_padding_observed_with_qwen3_now_validates():
    # Real failure from a local qwen3:8b run: components defined as C-01..C-10, coverage citing C-010 and C-1.
    comps = [{"id": f"C-{i:02d}", "name": f"Component {i}", "purpose": "Does one part of the job."} for i in range(1, 11)]
    data = {"overview": OVERVIEW, "components": comps, "coverage": [
        {"requirement_id": "FR-1", "component_ids": ["C-010"], "how": "Handled by the tenth component."},
        {"requirement_id": "FR-02", "component_ids": ["C-1", "C-02"], "how": "Handled by the first two."},
        {"requirement_id": "TR-001", "component_ids": ["c03"], "how": "Handled by the third component."}]}
    a = Approach.model_validate(data)
    assert [e.component_ids for e in a.coverage] == [["C-10"], ["C-01", "C-02"], ["C-03"]]
    assert coverage_feedback(a, REQS) is None  # FR-1 and TR-001 count as FR-01 and TR-01


def test_unknown_component_error_lists_the_defined_ids():
    bad = _approach("FR-01")
    bad["coverage"][0]["component_ids"] = ["C-11"]
    with pytest.raises(ValidationError, match=r"the components you defined are \['C-01', 'C-02'\]"):
        Approach.model_validate(bad)
