"""JSON contracts between agents (Pydantic). Every hand-off is validated against these.

Step 9: Requirements, the Extracteur's output.
Step 12: Approach, the Architecte's output.
Step 15: Risks, the Critique's output.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Priority = Literal["must", "should", "may"]

CATEGORY_PREFIX = {"functional": "FR", "technical": "TR", "implicit": "IR"}


_ID = re.compile(r"^\s*([A-Za-z]+)\s*-?\s*0*(\d+)\s*$")


def canonical_id(value: Any) -> Any:
    """Normalise ID spelling so the same ID always compares equal: C-010, C-10, c10 -> C-10; FR-1 -> FR-01.

    Small models pad numbers inconsistently between sections of one answer (observed with
    qwen3:8b defining C-10 but citing C-010). Normalising is deterministic and loses
    nothing, so it is done in code rather than retried."""
    if not isinstance(value, str):
        return value
    m = _ID.match(value)
    return f"{m[1].upper()}-{int(m[2]):02d}" if m else value


def _canonical_list(values: Any) -> Any:
    return [canonical_id(v) for v in values] if isinstance(values, list) else values


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def _trim_long_prose(cls, data: Any) -> Any:
        """Cut over-long prose fields to their limit instead of failing the whole answer.

        qwen3:8b repeated one 300+ character rationale across 5 retries even though the
        error named the field and the limit (run a85c6f). The limits keep the summary
        readable; a trimmed sentence loses little. Anchors are never trimmed: they are
        quotes checked against the RFP."""
        if not isinstance(data, dict):
            return data
        data = dict(data)
        for name, field in cls.model_fields.items():
            limit = next((m.max_length for m in field.metadata if hasattr(m, "max_length")), None)
            value = data.get(name)
            if name != "anchor" and limit and isinstance(value, str) and len(value.strip()) > limit:
                data[name] = value.strip()[: limit - 3].rstrip() + "..."
        return data


class Requirement(_Strict):
    id: str = Field(pattern=r"^(FR|TR|IR)-\d{2,3}$", description="FR-01 functional, TR-01 technical, IR-01 implicit")
    statement: str = Field(min_length=10, max_length=400, description="The requirement in one clear sentence")
    priority: Priority = Field(description="From the RFP's wording: must/shall = must, should = should, may/desirable = may")
    source_section: str = Field(description="Section ID from the RFP outline, e.g. 3.2")
    anchor: str = Field(min_length=8, max_length=300, description="Exact quote from that section, copied word for word")
    rationale: str | None = Field(
        default=None, max_length=300, description="Implicit requirements only: why the anchor implies this requirement"
    )

    _norm_id = field_validator("id", mode="before")(canonical_id)


class Ambiguity(_Strict):
    id: str = Field(pattern=r"^AMB-\d{2,3}$")
    description: str = Field(min_length=10, max_length=400, description="What is unclear or underspecified")
    source_section: str
    anchor: str = Field(min_length=8, max_length=300, description="Exact quote of the unclear passage")
    question: str = Field(min_length=10, max_length=300, description="Clarifying question to put to the client")

    _norm_id = field_validator("id", mode="before")(canonical_id)


class Requirements(_Strict):
    functional: list[Requirement] = Field(min_length=1)
    technical: list[Requirement]
    implicit: list[Requirement]
    ambiguities: list[Ambiguity]

    @model_validator(mode="after")
    def _check_ids(self) -> "Requirements":
        problems = []
        for category, prefix in CATEGORY_PREFIX.items():
            for req in getattr(self, category):
                if not req.id.startswith(prefix + "-"):
                    problems.append(f"{req.id} is in '{category}' but should start with {prefix}-")
                if category == "implicit" and not req.rationale:
                    problems.append(f"{req.id} is implicit and needs a rationale")
        ids = [r.id for r in self.all_requirements()] + [a.id for a in self.ambiguities]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            problems.append(f"duplicate IDs: {dupes}")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def all_requirements(self) -> list[Requirement]:
        return [*self.functional, *self.technical, *self.implicit]

    def requirement_ids(self) -> list[str]:
        return [r.id for r in self.all_requirements()]

    def by_id(self) -> dict[str, Requirement]:
        return {r.id: r for r in self.all_requirements()}


class Component(_Strict):
    id: str = Field(pattern=r"^C-\d{2}$", description="C-01, C-02, ...")
    name: str = Field(min_length=3, max_length=80)
    purpose: str = Field(min_length=10, max_length=400, description="What it does and the main technology choice")

    _norm_id = field_validator("id", mode="before")(canonical_id)


class CoverageEntry(_Strict):
    requirement_id: str
    component_ids: list[str] = Field(min_length=1)
    how: str = Field(min_length=10, max_length=300, description="How these components meet the requirement")

    _norm_req = field_validator("requirement_id", mode="before")(canonical_id)
    _norm_comps = field_validator("component_ids", mode="before")(_canonical_list)


class Approach(_Strict):
    overview: str = Field(min_length=50, max_length=1500, description="The solution in one paragraph")
    components: list[Component] = Field(min_length=1)
    coverage: list[CoverageEntry] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _fill_empty_coverage(cls, data: Any) -> Any:
        """A coverage entry with no component IDs: take the components its "how" names, else drop it.

        qwen3:8b wrote FR-14's "how" around "Policy Validation Service" but left component_ids
        empty on all 5 attempts (run 3393ce). Matching defined component names is deterministic;
        an entry with no match is dropped, so the requirement shows up as uncovered instead of
        failing the whole approach."""
        if not isinstance(data, dict) or not isinstance(data.get("coverage"), list):
            return data
        names = {c["id"]: str(c.get("name", "")).lower() for c in data.get("components") or []
                 if isinstance(c, dict) and c.get("id") and c.get("name")}
        coverage = []
        for entry in data["coverage"]:
            if isinstance(entry, dict) and not entry.get("component_ids"):
                how = str(entry.get("how", "")).lower()
                found = [cid for cid, name in names.items() if name and name in how]
                if not found:
                    continue
                entry = {**entry, "component_ids": found}
            coverage.append(entry)
        return {**data, "coverage": coverage}

    @model_validator(mode="after")
    def _check_refs(self) -> "Approach":
        problems = []
        comp_ids = [c.id for c in self.components]
        if len(set(comp_ids)) != len(comp_ids):
            problems.append("duplicate component IDs")
        known = set(comp_ids)
        for entry in self.coverage:
            unknown = [c for c in entry.component_ids if c not in known]
            if unknown:
                problems.append(f"{entry.requirement_id} maps to unknown components {unknown} "
                                f"(the components you defined are {sorted(known)})")
        req_ids = [e.requirement_id for e in self.coverage]
        dupes = sorted({r for r in req_ids if req_ids.count(r) > 1})
        if dupes:
            problems.append(f"requirements mapped more than once: {dupes} (list all components in one entry)")
        if problems:
            raise ValueError("; ".join(problems))
        return self


Level = Literal["high", "medium", "low"]
_LEVEL_SCORE = {"high": 3, "medium": 2, "low": 1}


class Risk(_Strict):
    id: str = Field(pattern=r"^R-\d{2}$")
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=10, max_length=500)
    severity: Level
    likelihood: Level
    mitigation: str = Field(min_length=10, max_length=400)
    requirement_ids: list[str] = Field(default_factory=list, description="Requirements this risk concerns")
    component_ids: list[str] = Field(default_factory=list, description="Components this risk concerns")

    _norm_id = field_validator("id", mode="before")(canonical_id)
    _norm_lists = field_validator("requirement_ids", "component_ids", mode="before")(_canonical_list)

    @model_validator(mode="after")
    def _cites_something(self) -> "Risk":
        if not self.requirement_ids and not self.component_ids:
            raise ValueError(f"{self.id} must cite at least one requirement ID or component ID")
        return self

    @property
    def score(self) -> int:
        return _LEVEL_SCORE[self.severity] * _LEVEL_SCORE[self.likelihood]


class BlockingGap(_Strict):
    description: str = Field(min_length=10, max_length=400, description="What the approach gets wrong or leaves out")
    requirement_ids: list[str] = Field(min_length=1)

    _norm_lists = field_validator("requirement_ids", mode="before")(_canonical_list)


class Risks(_Strict):
    risks: list[Risk] = Field(min_length=1)
    assumptions: list[str] = Field(description="Fragile assumptions the approach relies on")
    open_questions: list[str] = Field(description="Questions to put to the client")
    blocking_gaps: list[BlockingGap] = Field(description="Problems serious enough to send the approach back")

    def ranked(self) -> list[Risk]:
        """Highest severity x likelihood first; ties keep the Critique's order."""
        return sorted(self.risks, key=lambda r: -r.score)
