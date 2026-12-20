"""Step 20a: LLM-as-judge quality scores under a fixed rubric, and the judge's calibration.

The judge runs on a different model from the generator (config [judge], enforced by
config validation) to limit self-preference bias, at temperature 0. Its rubric lives in
prompts/judge.md and is versioned like the agents' prompts.

Calibration: you score a few summaries by hand with the same rubric in
eval/calibration/hand_scores.json. calibrate() runs the judge on the same summaries and
reports, per dimension, exact agreement, agreement within one point, and mean absolute
error. Those numbers say how far the judge's scores can be trusted.
"""

from __future__ import annotations

import json
from pathlib import Path
from statistics import mean
from typing import Any

from pydantic import BaseModel, Field

from eval.data import load_summary
from rfp_agent.llm import LLMClient
from rfp_agent.loader import load_rfp
from rfp_agent.merge import Summary, to_markdown
from rfp_agent.prompts import load_prompt
from rfp_agent.stage import parse_json

DIMENSIONS = ("grounding", "completeness", "approach_fit", "risk_quality", "clarity")


class DimensionScore(BaseModel):
    score: int = Field(ge=1, le=5)
    justification: str


class JudgeScores(BaseModel):
    grounding: DimensionScore
    completeness: DimensionScore
    approach_fit: DimensionScore
    risk_quality: DimensionScore
    clarity: DimensionScore

    def as_numbers(self) -> dict[str, int]:
        return {d: getattr(self, d).score for d in DIMENSIONS}


def judge_summary(client: LLMClient, summary: Summary, prompts_dir: str = "prompts") -> dict[str, Any]:
    rubric, version = load_prompt("judge", prompts_dir)
    message = f"RFP:\n\n{load_rfp(summary.source)}\n\n---\n\nSUMMARY:\n\n{to_markdown(summary)}"
    resp = client.chat([{"role": "system", "content": rubric}, {"role": "user", "content": message}],
                       format=JudgeScores.model_json_schema())
    scores = JudgeScores.model_validate(parse_json(resp.content))
    numbers = scores.as_numbers()
    return {"judge_model": client.model, "rubric_version": version, "scores": numbers,
            "mean": round(mean(numbers.values()), 2),
            "justifications": {d: getattr(scores, d).justification for d in DIMENSIONS},
            "input_tokens": resp.input_tokens, "output_tokens": resp.output_tokens}


def agreement(hand: list[dict[str, int]], judge: list[dict[str, int]]) -> dict[str, dict[str, float]]:
    """Per dimension: exact agreement, within-one agreement and mean absolute error."""
    out = {}
    for d in DIMENSIONS:
        diffs = [abs(h[d] - j[d]) for h, j in zip(hand, judge)]
        out[d] = {"exact": round(sum(x == 0 for x in diffs) / len(diffs), 2),
                  "within_1": round(sum(x <= 1 for x in diffs) / len(diffs), 2),
                  "mae": round(mean(diffs), 2)}
    return out


def calibrate(client: LLMClient, hand_scores_path: str | Path = "eval/calibration/hand_scores.json",
              prompts_dir: str = "prompts") -> dict[str, Any]:
    entries = json.loads(Path(hand_scores_path).read_text())["entries"]
    if not entries:
        raise ValueError(f"No hand scores yet in {hand_scores_path}: score a few summaries by hand first.")
    hand, judged = [], []
    for e in entries:
        hand.append({d: int(e["scores"][d]) for d in DIMENSIONS})
        judged.append(judge_summary(client, load_summary(e["summary"]), prompts_dir)["scores"])
    return {"judge_model": client.model, "n": len(entries), "agreement": agreement(hand, judged),
            "hand": hand, "judge": judged}
