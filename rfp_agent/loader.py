"""Step 1: load the input document (an RFP brief) from inputs/ as plain text."""

from __future__ import annotations

from pathlib import Path

SUPPORTED_SUFFIXES = {".md", ".txt"}


def load_rfp(path: str | Path) -> str:
    """Return the RFP brief as plain text with normalised line endings.

    Only text formats are accepted; PDF briefs are converted to text before they
    enter the pipeline (see ASSUMPTIONS.md), so every later step sees one format.
    """
    p = Path(path)
    if p.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ValueError(f"Unsupported input format {p.suffix!r}; expected one of {sorted(SUPPORTED_SUFFIXES)}")
    text = p.read_text(encoding="utf-8")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        raise ValueError(f"Input document {p} is empty")
    return text
