"""Step 19: the evaluation harness's inputs, loaded offline and separately from any run.

- The summary of a finished run (outputs/runs/<run_id>/summary.json).
- A hand-built ground-truth file derived from the RFP (eval/ground_truth.json).

Ground-truth items carry an anchor too, and load_ground_truth() checks every anchor
against the RFP, so the reference list is held to the same grounding standard as the
agents.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from rfp_agent.grounding import normalise
from rfp_agent.loader import load_rfp
from rfp_agent.merge import Summary
from rfp_agent.sections import parse_sections


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GTRequirement(_Strict):
    id: str = Field(pattern=r"^GT-[FTI]\d{2}$")
    category: Literal["functional", "technical", "implicit"]
    priority: Literal["must", "should", "may"]
    source_section: str
    statement: str
    anchor: str


class GTAmbiguity(_Strict):
    id: str = Field(pattern=r"^GT-A\d{2}$")
    source_section: str
    description: str
    anchor: str


class GroundTruth(_Strict):
    note: str = Field(alias="_note", default="")
    rfp: str
    requirements: list[GTRequirement] = Field(min_length=1)
    ambiguities: list[GTAmbiguity] = []


def load_ground_truth(path: str | Path = "eval/ground_truth.json") -> GroundTruth:
    gt = GroundTruth.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))
    ids = [r.id for r in gt.requirements] + [a.id for a in gt.ambiguities]
    if len(ids) != len(set(ids)):
        raise ValueError("Ground truth has duplicate IDs")
    index = parse_sections(load_rfp(gt.rfp))
    bad = [
        item.id
        for item in [*gt.requirements, *gt.ambiguities]
        if item.source_section not in index
        or normalise(item.anchor) not in normalise(index.full_text(item.source_section))
    ]
    if bad:
        raise ValueError(f"Ground-truth anchors not found in {gt.rfp}: {bad}")
    return gt


def load_summary(path: str | Path) -> Summary:
    """Accepts a summary.json file or a run folder."""
    p = Path(path)
    if p.is_dir():
        p = p / "summary.json"
    return Summary.model_validate_json(p.read_text(encoding="utf-8"))
