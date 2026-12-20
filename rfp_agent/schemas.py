"""JSON contracts between agents (Pydantic). Every hand-off is validated against these.

Step 9: Requirements, the Extracteur's output. Approach (step 12) and Risks (step 15)
are added in their own steps.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Priority = Literal["must", "should", "may"]

CATEGORY_PREFIX = {"functional": "FR", "technical": "TR", "implicit": "IR"}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Requirement(_Strict):
    id: str = Field(pattern=r"^(FR|TR|IR)-\d{2,3}$", description="FR-01 functional, TR-01 technical, IR-01 implicit")
    statement: str = Field(min_length=10, max_length=400, description="The requirement in one clear sentence")
    priority: Priority = Field(description="From the RFP's wording: must/shall = must, should = should, may/desirable = may")
    source_section: str = Field(description="Section ID from the RFP outline, e.g. 3.2")
    anchor: str = Field(min_length=8, max_length=300, description="Exact quote from that section, copied word for word")
    rationale: str | None = Field(
        default=None, max_length=300, description="Implicit requirements only: why the anchor implies this requirement"
    )


class Ambiguity(_Strict):
    id: str = Field(pattern=r"^AMB-\d{2,3}$")
    description: str = Field(min_length=10, max_length=400, description="What is unclear or underspecified")
    source_section: str
    anchor: str = Field(min_length=8, max_length=300, description="Exact quote of the unclear passage")
    question: str = Field(min_length=10, max_length=300, description="Clarifying question to put to the client")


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
