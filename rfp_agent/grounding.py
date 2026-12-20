"""Step 9a: plain-Python grounding checks on the Extracteur's output. No LLM involved.

1. Anchor check (errors). Every requirement and ambiguity must quote its source word
   for word, and its source section must exist in the index. An anchor that is not in
   the cited section is an error; if it appears in another section, the error says
   where, so the agent can fix the citation. Items that fail are "ungrounded" and are
   sent back in the step 10 retry.

2. Missed-obligation check (warnings). Every sentence in the RFP that contains an
   obligation word (must, shall, should, required) is listed if no requirement or
   ambiguity quotes from it. This gives the agent an in-run recall signal without an
   extra LLM call. These are warnings, not errors: some obligations, such as page
   limits for the proposal itself, are legitimately not solution requirements, so the
   agent decides whether to add them.

Matching is "word for word" after normalising what a copy can't be blamed for:
whitespace and line breaks, curly vs straight quotes, dash variants, and letter case.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from rfp_agent.schemas import Requirements
from rfp_agent.sections import SectionIndex

_OBLIGATION = re.compile(r"\b(must|shall|should|required|requires)\b", re.IGNORECASE)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
_TRANSLATE = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
                            "\u2013": "-", "\u2014": "-", "\u00a0": " "})


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_TRANSLATE)).strip().lower()


@dataclass(frozen=True)
class AnchorIssue:
    item_id: str
    problem: str  # "unknown_section" | "anchor_not_found" | "wrong_section"
    detail: str


@dataclass(frozen=True)
class Obligation:
    section_id: str
    sentence: str


@dataclass
class GroundingReport:
    issues: list[AnchorIssue] = field(default_factory=list)
    uncovered_obligations: list[Obligation] = field(default_factory=list)
    checked: int = 0
    obligations_total: int = 0

    @property
    def ungrounded_ids(self) -> list[str]:
        return sorted({i.item_id for i in self.issues})

    @property
    def ok(self) -> bool:
        """True when every anchor is grounded. Uncovered obligations are warnings only."""
        return not self.issues

    def feedback(self, max_obligations: int = 15) -> str:
        """Text for the agent: what to fix (errors) and what to consider adding (warnings)."""
        lines = []
        if self.issues:
            lines.append(f"ERRORS - {len(self.ungrounded_ids)} item(s) are not grounded in the RFP; fix or remove them:")
            lines += [f"- {i.item_id}: {i.detail}" for i in self.issues]
        if self.uncovered_obligations:
            shown = self.uncovered_obligations[:max_obligations]
            lines.append(
                f"WARNINGS - {len(self.uncovered_obligations)} of {self.obligations_total} obligation sentences are "
                "not quoted by any requirement or ambiguity. Add a requirement for each one that is a real "
                "requirement of the solution; ignore ones that are not:"
            )
            lines += [f'- [{o.section_id}] "{o.sentence}"' for o in shown]
            if len(self.uncovered_obligations) > len(shown):
                lines.append(f"- ... and {len(self.uncovered_obligations) - len(shown)} more")
        return "\n".join(lines) if lines else "All anchors are grounded and every obligation sentence is covered."

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "checked": self.checked,
            "ungrounded_ids": self.ungrounded_ids,
            "issues": [i.__dict__ for i in self.issues],
            "obligations_total": self.obligations_total,
            "uncovered_obligations": [o.__dict__ for o in self.uncovered_obligations],
        }


def obligation_sentences(index: SectionIndex) -> list[Obligation]:
    found = []
    for sid in index.ids():
        for sentence in _SENTENCE_SPLIT.split(index.get(sid).text):
            sentence = " ".join(sentence.split())
            if sentence and _OBLIGATION.search(sentence):
                found.append(Obligation(sid, sentence))
    return found


def check_grounding(reqs: Requirements, index: SectionIndex) -> GroundingReport:
    report = GroundingReport()
    items = [*reqs.all_requirements(), *reqs.ambiguities]
    report.checked = len(items)
    norm_sections = {sid: normalise(index.full_text(sid)) for sid in index.ids()}
    own_text = {sid: normalise(index.get(sid).text) for sid in index.ids()}

    for item in items:
        anchor = normalise(item.anchor)
        if item.source_section not in index:
            report.issues.append(AnchorIssue(item.id, "unknown_section",
                                             f"section '{item.source_section}' does not exist in the RFP"))
            continue
        if anchor in norm_sections[item.source_section]:
            continue
        elsewhere = [sid for sid, text in own_text.items() if anchor in text]
        if elsewhere:
            report.issues.append(AnchorIssue(item.id, "wrong_section",
                                             f"anchor is in section {elsewhere[0]}, not {item.source_section}"))
        else:
            report.issues.append(AnchorIssue(item.id, "anchor_not_found",
                                             f"anchor not found word for word in section {item.source_section}: "
                                             f'"{item.anchor[:80]}"'))

    anchors = [normalise(i.anchor) for i in items]
    obligations = obligation_sentences(index)
    report.obligations_total = len(obligations)
    for ob in obligations:
        sent = normalise(ob.sentence)
        if not any(a in sent or sent in a for a in anchors):
            report.uncovered_obligations.append(ob)
    return report
