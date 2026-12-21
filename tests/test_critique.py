import json

import pytest
from pydantic import ValidationError

from rfp_agent.config import Config
from rfp_agent.coverage import coverage_report
from rfp_agent.critique import run_critique, validate_risks_tool
from rfp_agent.llm import LLMResponse, ScriptedClient, ToolCall
from rfp_agent.loader import load_rfp
from rfp_agent.schemas import Approach, Requirements, Risks
from rfp_agent.sections import parse_sections
from rfp_agent.trace import Tracer, read_trace

INDEX = parse_sections(load_rfp("inputs/rfp_brief.md"))


def _req(id, priority="must"):
    return {"id": id, "statement": "A requirement statement here.", "priority": priority,
            "source_section": "3.2", "anchor": "Each extracted field must carry a confidence score"}


REQS = Requirements.model_validate({"functional": [_req("FR-01"), _req("FR-02", "should")],
                                    "technical": [_req("TR-01")], "implicit": [], "ambiguities": []})
APPROACH = Approach.model_validate({
    "overview": "A cloud-hosted intake pipeline on Azure Canada with OCR, extraction and a review workstation.",
    "components": [{"id": "C-01", "name": "Ingestion", "purpose": "Receives email, portal, fax and post."},
                   {"id": "C-02", "name": "Extraction", "purpose": "OCR plus field extraction with confidence."},
                   {"id": "C-03", "name": "Dashboard", "purpose": "Shows KPIs to supervisors."}],
    "coverage": [{"requirement_id": "FR-01", "component_ids": ["C-02"], "how": "Extraction assigns confidence."},
                 {"requirement_id": "FR-02", "component_ids": ["C-01", "C-02"], "how": "Both together handle it."}],
})


def _risk(id="R-01", severity="high", likelihood="high", req_ids=("FR-01",), comp_ids=()):
    return {"id": id, "title": "OCR quality on faxes", "description": "Fax scans may be too noisy to extract.",
            "severity": severity, "likelihood": likelihood, "mitigation": "Add image clean-up and human review.",
            "requirement_ids": list(req_ids), "component_ids": list(comp_ids)}


def _risks(*risks, gaps=()):
    return {"risks": list(risks) or [_risk()], "assumptions": ["Fax volume is low."],
            "open_questions": ["What share of claims arrive by fax?"], "blocking_gaps": list(gaps)}


def test_risk_must_cite_an_id_and_ranking_uses_severity_times_likelihood():
    with pytest.raises(ValidationError, match="at least one"):
        Risks.model_validate(_risks(_risk(req_ids=())))
    r = Risks.model_validate(_risks(_risk("R-01", "low", "low"), _risk("R-02", "high", "medium")))
    assert [x.id for x in r.ranked()] == ["R-02", "R-01"]


def test_coverage_report_finds_weak_spots():
    rep = coverage_report(APPROACH, REQS)
    assert rep == {"uncovered_requirements": ["TR-01"], "components_covering_nothing": ["C-03"],
                   "must_haves_on_single_component": ["FR-01"]}


def test_validate_risks_flags_invented_ids():
    v = validate_risks_tool(APPROACH, REQS).func
    assert v(draft=_risks()) == "Valid: every cited ID exists."
    out = v(draft=_risks(_risk(req_ids=("FR-77",), comp_ids=("C-09",)),
                         gaps=[{"description": "Residency is not addressed.", "requirement_ids": ["TR-99"]}]))
    assert "FR-77" in out and "C-09" in out and "TR-99" in out


def test_critique_end_to_end(tmp_path):
    client = ScriptedClient([
        LLMResponse(content="", tool_calls=[ToolCall("check_coverage", {})]),
        LLMResponse(content=json.dumps(_risks(_risk(req_ids=("FR-77",))))),  # invented ID
        LLMResponse(content=json.dumps(_risks(gaps=[{"description": "TR-01 residency is not covered.",
                                                     "requirement_ids": ["TR-01"]}]))),
    ])
    tracer = Tracer(tmp_path / "t.jsonl", run_id="r", model="m")
    risks = run_critique(client, tracer, Config().override("loop", check_nudge=False), INDEX, REQS, APPROACH)
    assert len(risks.blocking_gaps) == 1
    first = client.requests[0]["messages"][1]["content"]
    assert '"requirements"' in first and '"approach"' in first  # step 14
    assert "TR-01" in client.requests[1]["messages"][-1]["content"]  # check_coverage result reached the model
    events = [r["event"] for r in read_trace(tmp_path / "t.jsonl") if r["type"] == "event"]
    assert events == ["validation_retry", "stage_done"]
