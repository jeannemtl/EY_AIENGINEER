"""Step 2: parse the RFP once into an index of numbered sections, held in memory for the run."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Matches "## 3.2 Information extraction", "3.2 Information extraction", "## 5. Regulatory".
_HEADING = re.compile(r"^(?:#{1,6}\s*)?(?P<num>\d+(?:\.\d+)*)\.?\s+(?P<title>\S.*)$")
_MD_HEADING = re.compile(r"^#{1,6}\s+(?P<title>\S.*)$")

PREAMBLE_ID = "0"
PARAGRAPH_PREFIX = "P"  # fallback IDs (P1, P2, ...) for briefs with no numbered headings


def _looks_like_heading(line: str, title: str) -> bool:
    """Markdown headings are trusted. A plain numbered line is a heading only if its
    title reads like one: short and not a full sentence ending in a period, which is
    how numbered list items ("2. Train supervisors.") usually look."""
    if line.lstrip().startswith("#"):
        return True
    return len(title) <= 80 and not title.rstrip().endswith((".", ";", ":"))


def _continues_outline(prev: str, candidate: str) -> bool:
    """Whether heading number `candidate` may follow heading `prev` in an outline.

    After 3.1 the outline can go one level deeper (3.1.1), move forward among siblings
    (3.2, or 3.4 if numbers are skipped) or move forward at any ancestor level (4, 5).
    Anything else, such as a "1" that restarts inside section 6.2, is a numbered list
    item, not a heading.
    """
    p = [int(x) for x in prev.split(".")]
    c = [int(x) for x in candidate.split(".")]
    if len(c) == len(p) + 1 and c[:-1] == p:
        return True  # one level deeper
    if len(c) <= len(p) and c[:-1] == p[: len(c) - 1] and c[-1] > p[len(c) - 1]:
        return True  # forward at the same or an ancestor level
    return False


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    text: str  # the section's own body, without its subsections

    @property
    def parent_id(self) -> str | None:
        return self.id.rsplit(".", 1)[0] if "." in self.id else None


@dataclass
class SectionIndex:
    sections: dict[str, Section] = field(default_factory=dict)

    def __contains__(self, section_id: str) -> bool:
        return section_id in self.sections

    def get(self, section_id: str) -> Section | None:
        return self.sections.get(section_id)

    def ids(self) -> list[str]:
        return list(self.sections)

    def outline(self) -> str:
        """One line per section, used to tell agents which section IDs exist."""
        return "\n".join(f"{s.id} {s.title}" for s in self.sections.values())

    def full_text(self, section_id: str) -> str:
        """The section and all its subsections, in document order."""
        parts = [
            f"[{s.id}] {s.title}\n{s.text}"
            for s in self.sections.values()
            if s.id == section_id or s.id.startswith(section_id + ".")
        ]
        return "\n\n".join(parts)


def parse_sections(text: str) -> SectionIndex:
    """Split the document on numbered headings. Text before the first numbered heading is section 0.

    A numbered line only counts as a heading if it reads like a title and continues the
    outline (see _looks_like_heading and _continues_outline); otherwise it stays in the current section's text. If the document
    has no numbered headings at all, it is split into paragraphs P1, P2, ... instead,
    so every anchor still has an address.
    """
    index = SectionIndex()
    current_id, current_title, buf = PREAMBLE_ID, "Preamble", []
    last_heading: str | None = None

    def flush() -> None:
        body = "\n".join(buf).strip()
        if current_id == PREAMBLE_ID and not body:
            return
        index.sections[current_id] = Section(current_id, current_title, body)

    for line in text.split("\n"):
        m = _HEADING.match(line.strip())
        if (
            m
            and _looks_like_heading(line, m["title"])
            and (last_heading is None or _continues_outline(last_heading, m["num"]))
        ):
            flush()
            current_id, current_title, buf = m["num"], m["title"].strip(), []
            last_heading = current_id
            continue
        md = _MD_HEADING.match(line.strip())
        if md and current_id == PREAMBLE_ID:
            current_title = md["title"].strip()  # document title names the preamble
            continue
        buf.append(line)
    flush()
    if last_heading is None:
        return _paragraph_index(text)
    return index


def _paragraph_index(text: str) -> SectionIndex:
    """Fallback for unnumbered briefs: each blank-line-separated paragraph becomes P1, P2, ..."""
    index = SectionIndex()
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    for i, para in enumerate(paragraphs, start=1):
        first_line = para.split("\n", 1)[0].lstrip("# ").strip()
        sid = f"{PARAGRAPH_PREFIX}{i}"
        index.sections[sid] = Section(sid, first_line[:60], para)
    return index
