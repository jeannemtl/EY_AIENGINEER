import json

from rfp_agent.config import Config
from rfp_agent.extracteur import build_extracteur, render_rfp, run_extracteur
from rfp_agent.llm import LLMResponse, ScriptedClient, ToolCall
from rfp_agent.loader import load_rfp
from rfp_agent.prompts import load_prompt
from rfp_agent.rfp_tools import lookup_section_tool, search_rfp_tool, validate_requirements_tool
from rfp_agent.sections import parse_sections
from rfp_agent.trace import Tracer, read_trace

INDEX = parse_sections(load_rfp("inputs/rfp_brief.md"))


def _req(id, section, anchor):
    return {"id": id, "statement": "A requirement statement here.", "priority": "must",
            "source_section": section, "anchor": anchor}


def _doc(*functional):
    return {"functional": list(functional), "technical": [], "implicit": [], "ambiguities": []}


GOOD = _req("FR-01", "3.2", "Each extracted field must carry a confidence score")
BAD = _req("FR-02", "3.2", "must run on a quantum computer")


def test_search_rfp_returns_exact_sentences_with_sections():
    res = search_rfp_tool(INDEX).func(query="SOC 2 report")
    assert res["matches"][0]["section_id"] == "4.2"
    assert "SOC 2 Type II report" in res["matches"][0]["sentence"]


def test_lookup_section_includes_subsections_and_reports_bad_ids():
    assert "SOAP API" in lookup_section_tool(INDEX).func(section_id="3")["text"]
    assert "Valid IDs" in lookup_section_tool(INDEX).func(section_id="42")["error"]


def test_validate_requirements_reports_schema_then_grounding():
    v = validate_requirements_tool(INDEX).func
    assert v(draft={"functional": []}).startswith("SCHEMA ERRORS")
    out = v(draft=_doc(GOOD, BAD))
    assert "FR-02" in out and "ERRORS" in out and "WARNINGS" in out


def test_prompt_version_is_a_content_hash():
    text, version = load_prompt("extracteur")
    assert "validate_requirements" in text and len(version) == 10


def test_render_rfp_shows_section_ids():
    assert "[3.2] Information extraction" in render_rfp(INDEX)


def test_extracteur_end_to_end_drops_items_still_ungrounded(tmp_path):
    cfg = Config().override("validation", max_retries=1).override("loop", check_nudge=False)
    responses = [
        LLMResponse(content="", tool_calls=[ToolCall("search_rfp", {"query": "confidence score"})]),
        LLMResponse(content=json.dumps(_doc(GOOD, BAD))),  # attempt 1: FR-02 ungrounded
        LLMResponse(content=json.dumps(_doc(GOOD, BAD))),  # retry: still ungrounded
    ]
    client = ScriptedClient(responses)
    tracer = Tracer(tmp_path / "t.jsonl", run_id="r", model="m")
    reqs = run_extracteur(client, tracer, cfg, INDEX)
    assert reqs.requirement_ids() == ["FR-01"]
    assert "[3.2] Information extraction" in client.requests[0]["messages"][1]["content"]
    assert {d["function"]["name"] for d in client.requests[0]["tools"]} == \
        {"search_rfp", "lookup_section", "validate_requirements"}
    events = [r["event"] for r in read_trace(tmp_path / "t.jsonl") if r["type"] == "event"]
    assert events == ["validation_retry", "stage_unresolved", "dropped_ungrounded", "stage_done"]
    assert build_extracteur(client, tracer, cfg, INDEX).spec.prompt_version == load_prompt("extracteur")[1]


def test_every_prompt_file_is_documented_in_notes():
    from pathlib import Path
    notes = Path("prompts/NOTES.md").read_text()
    for p in Path("prompts").glob("*.md"):
        if p.name != "NOTES.md":
            assert f"## {p.name}" in notes, f"{p.name} missing from prompts/NOTES.md"


def test_prompts_scope_out_proposal_deliverables():
    from pathlib import Path
    assert "not requirements of the solution" in Path("prompts/extracteur.md").read_text()
    arch = Path("prompts/architecte.md").read_text()
    assert "small" in arch and "not one component per document" in arch
