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
