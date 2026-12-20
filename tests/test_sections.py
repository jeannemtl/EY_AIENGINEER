from rfp_agent.loader import load_rfp
from rfp_agent.sections import parse_sections


def test_parses_numbered_markdown_sections():
    idx = parse_sections(load_rfp("inputs/rfp_brief.md"))
    assert {"0", "1", "1.1", "3.2", "4.4", "8"} <= set(idx.ids())
    assert idx.get("3.2").title == "Information extraction"
    assert "confidence score" in idx.get("3.2").text
    assert idx.get("3.2").parent_id == "3"


def test_section_text_excludes_subsections_but_full_text_includes_them():
    idx = parse_sections(load_rfp("inputs/rfp_brief.md"))
    assert "SOAP API" not in idx.get("3").text
    assert "SOAP API" in idx.full_text("3")


def test_plain_text_headings_and_preamble():
    idx = parse_sections("Intro line\n1 Scope\nDo things.\n1.1 Detail\nMore.\n")
    assert idx.get("0").text == "Intro line"
    assert idx.get("1").text == "Do things."
    assert idx.get("1.1").text == "More."
    assert "1.1 Detail" in idx.outline()


def test_numbered_list_inside_a_section_is_not_a_heading():
    text = "1 Scope\nIntro.\n1.1 Training\nThe vendor shall:\n1. Train agents.\n2. Train supervisors.\n2 Terms\nPay.\n"
    idx = parse_sections(text)
    assert idx.ids() == ["1", "1.1", "2"]
    assert "1. Train agents." in idx.get("1.1").text
    assert "2. Train supervisors." in idx.get("1.1").text
    assert idx.get("2").text == "Pay."


def test_unnumbered_brief_falls_back_to_paragraph_ids():
    text = "# Brief\n\nWe need a portal.\n\nIt must support SSO.\n"
    idx = parse_sections(text)
    assert idx.ids() == ["P1", "P2", "P3"]
    assert idx.get("P3").text == "It must support SSO."


def test_list_restarting_inside_a_deep_section_is_rejected_by_outline_rule():
    # "1 Provide on-site training" has no period, so only the outline rule catches it.
    text = "6 Implementation\n6.2 Training\nScope:\n1 Provide on-site training\n7 Terms\nPay.\n"
    idx = parse_sections(text)
    assert idx.ids() == ["6", "6.2", "7"]
    assert "1 Provide on-site training" in idx.get("6.2").text


def test_outline_rule_allows_depth_and_forward_skips_only():
    from rfp_agent.sections import _continues_outline as ok
    assert ok("3.1", "3.1.1") and ok("3.1", "3.2") and ok("3.1", "3.4") and ok("3.1", "4")
    assert not ok("3.1", "1") and not ok("3.1", "3.1") and not ok("3.1", "3.1.1.1") and not ok("6.2", "2")
