import json

from rfp_agent.cli import main
from rfp_agent.loader import load_rfp
from rfp_agent.merge import merge
from rfp_agent.schemas import Approach, Requirements, Risks
from rfp_agent.sections import parse_sections
from rfp_agent.traceability import check, explain
from tests.test_pipeline import APPROACH, REQS, RISKS

INDEX = parse_sections(load_rfp("inputs/rfp_brief.md"))


def _summary(reqs=REQS, approach=APPROACH, risks=RISKS):
    return merge("r", "m", {}, "inputs/rfp_brief.md", 0, Requirements.model_validate(reqs),
                 Approach.model_validate(approach), Risks.model_validate(risks))


def test_all_claims_traceable_in_a_grounded_summary():
    out = check(_summary(), INDEX)
    assert out["traceable_share"] == 1.0 and out["claims"] == 2 + 2 + 2


def test_broken_chains_are_reported():
    reqs = json.loads(json.dumps(REQS))
    reqs["functional"][0]["anchor"] = "this quote is not in the RFP at all"
    out = check(_summary(reqs=reqs), INDEX)
    # FR-01 ungrounded -> C-01 (covers only FR-01) and both risks (cite only FR-01) lose their chain
    assert out["broken"] == {"requirements": ["FR-01"], "components": ["C-01"], "risks": ["R-02", "R-01"]}


def test_explain_risk_component_requirement():
    s = _summary()
    assert '<- RFP §3.2: "Each extracted field must carry a confidence score"' in explain(s, "R-01")
    assert "C-02 Hosting" in explain(s, "C-02") and "covers TR-01" in explain(s, "C-02")
    assert explain(s, "ZZ-9").startswith("No requirement")


def test_cli_explain(tmp_path, capsys):
    (tmp_path / "summary.json").write_text(_summary().model_dump_json())
    assert main(["explain", str(tmp_path), "FR-01"]) == 0
    assert "RFP §3.2" in capsys.readouterr().out
