"""Step 2: parse the RFP once into an index of numbered sections, held in memory for the run."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Matches "## 3.2 Information extraction", "3.2 Information extraction", "## 5. Regulatory".
_HEADING = re.compile(r"^(?:#{1,6}\s*)?(?P<num>\d+(?:\.\d+)*)\.?\s+(?P<title>\S.*)$")
_MD_HEADING = re.compile(r"^#{1,6}\s+(?P<title>\S.*)$")

PREAMBLE_ID = "0"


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
    """Split the document on numbered headings. Text before the first numbered heading is section 0."""
    index = SectionIndex()
    current_id, current_title, buf = PREAMBLE_ID, "Preamble", []

    def flush() -> None:
        body = "\n".join(buf).strip()
        if current_id == PREAMBLE_ID and not body:
            return
        index.sections[current_id] = Section(current_id, current_title, body)

    for line in text.split("\n"):
        m = _HEADING.match(line.strip())
        if m:
            flush()
            current_id, current_title, buf = m["num"], m["title"].strip(), []
            continue
        md = _MD_HEADING.match(line.strip())
        if md and current_id == PREAMBLE_ID:
            current_title = md["title"].strip()  # document title names the preamble
            continue
        buf.append(line)
    flush()
    return index
