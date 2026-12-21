import json

from rfp_agent.config import Config
from rfp_agent.llm import LLMResponse, ScriptedClient
from rfp_agent.merge import to_markdown
from rfp_agent.pipeline import run_pipeline
from rfp_agent.trace import read_trace

REQS = {"functional": [{"id": "FR-01", "statement": "Extract fields with a confidence score.", "priority": "must",
                        "source_section": "3.2", "anchor": "Each extracted field must carry a confidence score"}],
        "technical": [{"id": "TR-01", "statement": "Store all claimant data in Canada.", "priority": "must",
                       "source_section": "4.1", "anchor": "stored and processed in Canadian data centres"}],
        "implicit": [], "ambiguities": [{"id": "AMB-01", "description": "Complexity tiers are undefined.",
                                         "source_section": "3.3", "anchor": "and by complexity",
                                         "question": "Which complexity tiers do you use?"}]}
APPROACH = {"overview": "An intake pipeline on Azure Canada with OCR, extraction and a review workstation.",
            "components": [{"id": "C-01", "name": "Extraction", "purpose": "OCR and field extraction with confidence."},
                           {"id": "C-02", "name": "Hosting", "purpose": "Azure Canada Central tenancy."}],
            "coverage": [{"requirement_id": "FR-01", "component_ids": ["C-01"], "how": "Extraction scores each field."},
                         {"requirement_id": "TR-01", "component_ids": ["C-02"], "how": "All storage in Canada Central."}]}


def _risk(n, sev, lik):
    return {"id": f"R-0{n}", "title": f"Risk {n}", "description": "Something could go wrong here.",
            "severity": sev, "likelihood": lik, "mitigation": "Do something sensible about it.",
            "requirement_ids": ["FR-01"], "component_ids": []}


RISKS = {"risks": [_risk(1, "low", "low"), _risk(2, "high", "high")], "assumptions": ["Fax volume is low."],
         "open_questions": ["What share of claims arrive by fax?"], "blocking_gaps": []}


def test_full_pipeline_writes_summary_trace_and_config(tmp_path):
    client = ScriptedClient([LLMResponse(content=json.dumps(x), input_tokens=100, output_tokens=50)
                             for x in (REQS, APPROACH, RISKS)])
    summary, run_dir = run_pipeline(Config().override("loop", check_nudge=False), client=client, out_root=str(tmp_path))
    assert {p.name for p in run_dir.iterdir()} == {"config.json", "trace.jsonl", "summary.json", "summary.md"}
    saved = json.loads((run_dir / "summary.json").read_text())
    assert saved["requirements"]["functional"][0]["id"] == "FR-01"
    assert [r["id"] for r in saved["risks"]["risks"]] == ["R-02", "R-01"]  # ranked by the merge
    assert set(saved["prompt_versions"]) == {"extracteur", "architecte", "critique"}
    events = [r["event"] for r in read_trace(run_dir / "trace.jsonl") if r["type"] == "event"]
    assert events[0] == "run_start" and events[-1] == "run_end"
    md = (run_dir / "summary.md").read_text()
    assert "| FR-01 | Extraction |" in md and "Which complexity tiers" in md


def test_markdown_lists_unresolved_gaps():
    from rfp_agent.merge import merge
    from rfp_agent.schemas import Approach, Requirements, Risks
    risks = dict(RISKS, blocking_gaps=[{"description": "Residency not proven.", "requirement_ids": ["TR-01"]}])
    s = merge("r", "m", {}, "x.md", 1, Requirements.model_validate(REQS), Approach.model_validate(APPROACH),
              Risks.model_validate(risks))
    assert "Unresolved blocking gaps (after 1 revision round(s))" in to_markdown(s)


def test_rfp_too_long_for_context_fails_fast():
    import pytest

    from rfp_agent.pipeline import check_context
    check_context("x" * 4000, 16384)  # ~1000 tokens: fine
    with pytest.raises(ValueError, match="Raise num_ctx"):
        check_context("x" * 40000, 16384)  # ~10000 tokens > half of 16384
