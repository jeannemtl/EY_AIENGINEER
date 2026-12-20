"""The agents' tools that read the RFP (shared) and the Extracteur's self-check (step 7).

Each factory binds a tool to the run's section index. All are plain, read-only Python.
"""

from __future__ import annotations

import re

from pydantic import ValidationError

from rfp_agent.grounding import check_grounding
from rfp_agent.schemas import Requirements
from rfp_agent.sections import SectionIndex
from rfp_agent.tools import Tool

_WORD = re.compile(r"[a-z0-9]+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
MAX_SEARCH_HITS = 8


def lookup_section_tool(index: SectionIndex) -> Tool:
    def lookup_section(section_id: str) -> dict:
        if section_id not in index:
            return {"error": f"No section '{section_id}'. Valid IDs: {index.ids()}"}
        return {"section_id": section_id, "text": index.full_text(section_id)}

    return Tool(
        "lookup_section",
        "Return the full text of one RFP section, including its subsections.",
        {"type": "object", "properties": {"section_id": {"type": "string", "description": "e.g. 3.2"}},
         "required": ["section_id"]},
        lookup_section,
    )


def search_rfp_tool(index: SectionIndex) -> Tool:
    sentences = [
        (sid, " ".join(s.split()))
        for sid in index.ids()
        for s in _SENTENCE_SPLIT.split(index.get(sid).text)
        if s.strip()
    ]

    def search_rfp(query: str) -> dict:
        terms = set(_WORD.findall(query.lower()))
        if not terms:
            return {"error": "Query has no searchable words."}
        scored = []
        for sid, sentence in sentences:
            hits = len(terms & set(_WORD.findall(sentence.lower())))
            if hits:
                scored.append((hits, sid, sentence))
        scored.sort(key=lambda x: -x[0])
        return {"query": query, "matches": [{"section_id": sid, "sentence": s}
                                            for _, sid, s in scored[:MAX_SEARCH_HITS]]}

    return Tool(
        "search_rfp",
        "Keyword search over the RFP. Returns the best-matching sentences with their section IDs, "
        "copied exactly, so they can be used as anchors.",
        {"type": "object", "properties": {"query": {"type": "string", "description": "keywords, e.g. 'encryption at rest'"}},
         "required": ["query"]},
        search_rfp,
    )


def validate_requirements_tool(index: SectionIndex) -> Tool:
    def validate_requirements(draft: dict) -> str:
        try:
            reqs = Requirements.model_validate(draft)
        except ValidationError as e:
            errors = [f"- {'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in e.errors()[:20]]
            return "SCHEMA ERRORS - fix these first:\n" + "\n".join(errors)
        return check_grounding(reqs, index).feedback()

    return Tool(
        "validate_requirements",
        "Check a draft requirements JSON: schema errors, anchors not found in their section, and obligation "
        "sentences in the RFP that no item covers yet. Call it before giving the final answer.",
        {"type": "object", "properties": {"draft": {"type": "object", "description": "the full requirements JSON"}},
         "required": ["draft"]},
        validate_requirements,
    )
