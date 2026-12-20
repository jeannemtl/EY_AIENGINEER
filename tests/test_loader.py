import pytest

from rfp_agent.loader import load_rfp


def test_loads_bundled_rfp():
    text = load_rfp("inputs/rfp_brief.md")
    assert "Intelligent Claims Intake Platform" in text
    assert "\r" not in text


def test_rejects_unsupported_format(tmp_path):
    f = tmp_path / "brief.pdf"
    f.write_bytes(b"%PDF")
    with pytest.raises(ValueError):
        load_rfp(f)


def test_rejects_empty(tmp_path):
    f = tmp_path / "brief.md"
    f.write_text("   \n")
    with pytest.raises(ValueError):
        load_rfp(f)
