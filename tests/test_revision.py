import json

from rfp_agent.config import Config
from rfp_agent.llm import LLMResponse, ScriptedClient
from rfp_agent.loader import load_rfp
from rfp_agent.pipeline import design_and_review
from rfp_agent.schemas import Requirements
from rfp_agent.sections import parse_sections
from rfp_agent.trace import Tracer, read_trace

INDEX = parse_sections(load_rfp("inputs/rfp_brief.md"))
REQS = Requirements.model_validate({"functional": [{
    "id": "FR-01", "statement": "A requirement statement here.", "priority": "must", "source_section": "3.2",
    "anchor": "Each extracted field must carry a confidence score"}], "technical": [], "implicit": [], "ambiguities": []})


def _approach(name):
    return LLMResponse(content=json.dumps({
        "overview": "An intake pipeline with OCR, extraction and a review workstation, hosted in Canada.",
        "components": [{"id": "C-01", "name": name, "purpose": "Extracts fields with confidence scores."}],
        "coverage": [{"requirement_id": "FR-01", "component_ids": ["C-01"], "how": "Extraction assigns confidence."}],
    }))


def _risks(gaps):
    return LLMResponse(content=json.dumps({
        "risks": [{"id": "R-01", "title": "Low OCR quality", "description": "Faxes may be unreadable.",
                   "severity": "high", "likelihood": "medium", "mitigation": "Image clean-up and human review.",
                   "requirement_ids": ["FR-01"], "component_ids": []}],
        "assumptions": [], "open_questions": [],
        "blocking_gaps": [{"description": "No human review below the confidence threshold.",
                           "requirement_ids": ["FR-01"]}] * gaps,
    }))


def _run(tmp_path, responses, **revision):
    client = ScriptedClient(responses)
    tracer = Tracer(tmp_path / "t.jsonl", run_id="r", model="m")
    cfg = Config().override("loop", check_nudge=False)
    cfg = cfg.override("revision", **revision) if revision else cfg
    out = design_and_review(client, tracer, cfg, INDEX, REQS)
    events = [r["event"] for r in read_trace(tmp_path / "t.jsonl") if r["type"] == "event" and r["agent"] == "pipeline"]
    return out, client, events


def test_no_gaps_means_no_revision(tmp_path):
    (approach, risks, rounds), client, events = _run(tmp_path, [_approach("Extraction"), _risks(0)])
    assert rounds == 0 and events == [] and len(client.requests) == 2


def test_gaps_trigger_one_revision_that_resolves_them(tmp_path):
    (approach, risks, rounds), client, events = _run(
        tmp_path, [_approach("Extraction"), _risks(1), _approach("Extraction + review"), _risks(0)])
    assert rounds == 1 and approach.components[0].name == "Extraction + review" and not risks.blocking_gaps
    revision_msg = client.requests[2]["messages"][1]["content"]
    assert "No human review below the confidence threshold" in revision_msg and '"Extraction"' in revision_msg
    assert events == ["revision_round"]


def test_round_cap_leaves_remaining_gaps_visible(tmp_path):
    (approach, risks, rounds), client, events = _run(
        tmp_path, [_approach("Alpha"), _risks(1), _approach("Beta"), _risks(1)])
    assert rounds == 1 and len(risks.blocking_gaps) == 1
    assert events == ["revision_round", "gaps_unresolved"]


def test_zero_rounds_disables_revision(tmp_path):
    (_, risks, rounds), client, events = _run(tmp_path, [_approach("Alpha"), _risks(1)], max_rounds=0)
    assert rounds == 0 and events == ["gaps_unresolved"]
