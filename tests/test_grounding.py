from rfp_agent.grounding import check_grounding, normalise, obligation_sentences
from rfp_agent.loader import load_rfp
from rfp_agent.schemas import Requirements
from rfp_agent.sections import parse_sections

INDEX = parse_sections(load_rfp("inputs/rfp_brief.md"))


def _req(id, section, anchor):
    return {"id": id, "statement": "A requirement statement here.", "priority": "must",
            "source_section": section, "anchor": anchor}


def _reqs(*functional, ambiguities=()):
    return Requirements.model_validate({"functional": list(functional), "technical": [], "implicit": [],
                                        "ambiguities": list(ambiguities)})


def test_grounded_anchor_passes_with_normalised_whitespace_quotes_and_case():
    r = _reqs(_req("FR-01", "3.2", "Each  extracted\nfield must carry a CONFIDENCE score"))
    report = check_grounding(r, INDEX)
    assert report.ok and report.checked == 1


def test_quote_from_subsection_counts_for_parent_section():
    assert check_grounding(_reqs(_req("FR-01", "3", "through its existing SOAP API")), INDEX).ok


def test_three_kinds_of_ungrounded_anchor():
    r = _reqs(
        _req("FR-01", "9.9", "through its existing SOAP API"),
        _req("FR-02", "3.2", "through its existing SOAP API"),
        _req("FR-03", "3.2", "must support blockchain ledger integration"),
    )
    report = check_grounding(r, INDEX)
    problems = {i.item_id: i.problem for i in report.issues}
    assert problems == {"FR-01": "unknown_section", "FR-02": "wrong_section", "FR-03": "anchor_not_found"}
    assert "section 3.5" in report.issues[1].detail
    assert report.ungrounded_ids == ["FR-01", "FR-02", "FR-03"] and not report.ok
    assert "ERRORS - 3 item(s)" in report.feedback()


def test_ambiguity_anchors_are_checked_too():
    amb = {"id": "AMB-01", "description": "Complexity is undefined.", "source_section": "3.3",
           "anchor": "and by risk appetite", "question": "Which tiers do you use?"}
    report = check_grounding(_reqs(_req("FR-01", "3.2", "Each extracted field"), ambiguities=[amb]), INDEX)
    assert report.ungrounded_ids == ["AMB-01"]


def test_obligation_sentences_found_in_rfp():
    obs = obligation_sentences(INDEX)
    texts = [o.sentence for o in obs]
    assert any("99.5%" in t for t in texts)
    assert any(o.section_id == "4.2" and "SOC 2" in o.sentence for o in obs)
    assert not any("approximately 1.2 million" in t for t in texts)  # background, no obligation word


def test_uncovered_obligations_are_warnings_not_errors():
    r = _reqs(_req("FR-01", "4.3", "Availability during business hours must be at least 99.5%"))
    report = check_grounding(r, INDEX)
    assert report.ok  # warnings don't fail the check
    uncovered = [o.sentence for o in report.uncovered_obligations]
    assert not any("99.5%" in s for s in uncovered)  # covered by FR-01's anchor
    assert any("SOC 2" in s for s in uncovered)
    assert len(uncovered) == report.obligations_total - 1
    fb = report.feedback(max_obligations=100)
    assert "WARNINGS - 34 of 35" in fb and "[4.2]" in fb
    assert "... and 19 more" in report.feedback()  # default shows 15


def test_normalise():
    assert normalise("\u201cHello\u201d \u2013  World\n") == '"hello" - world'
