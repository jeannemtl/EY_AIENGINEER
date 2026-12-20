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
    approach = run_architecte(client, tracer, Config(), INDEX, REQS)
    assert len(approach.coverage) == 3
    first_user = client.requests[0]["messages"][1]["content"]
    assert '"FR-01"' in first_user  # step 11: requirements JSON injected
    assert "not mapped" in client.requests[2]["messages"][-1]["content"]
    events = [r["event"] for r in read_trace(tmp_path / "t.jsonl") if r["type"] == "event"]
    assert events == ["validation_retry", "stage_done"]
