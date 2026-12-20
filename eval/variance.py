"""Step 21: run the pipeline N times per configuration and measure variance.

Two kinds of variance:
- in the scores: mean, standard deviation, min and max of each metric across runs;
- in the content: how much the extracted requirement sets overlap between runs. For each
  pair of runs, requirements are matched with the same rule as step 20, and overlap is
  matched / (|A| + |B| - matched), a Jaccard index over matched requirements. 1.0 means
  both runs found the same requirements; low values mean the extraction is unstable even
  if recall looks similar.
Runs that fail (no valid summary) are counted, giving the schema-validity rate.
"""

from __future__ import annotations

from itertools import combinations
from statistics import mean, pstdev
from typing import Any, Callable

from eval.matching import EmbedFn, match_requirements
from rfp_agent.merge import Summary


def stats(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    return {"mean": round(mean(values), 3), "std": round(pstdev(values), 3),
            "min": round(min(values), 3), "max": round(max(values), 3)}


def pairwise_overlap(summaries: list[Summary], embed: EmbedFn, match_threshold: float) -> dict[str, Any]:
    """Mean Jaccard overlap of extracted requirements across all pairs of runs (embedding matches only)."""
    values = []
    for a, b in combinations(summaries, 2):
        ea = {r.id: r.statement for r in a.requirements.all_requirements()}
        eb = {r.id: r.statement for r in b.requirements.all_requirements()}
        m = len(match_requirements(ea, eb, embed, match_threshold, match_threshold))
        union = len(ea) + len(eb) - m
        values.append(m / union if union else 1.0)
    return {"pairs": len(values), "overlap": stats(values)}


def run_trials(n: int, run_once: Callable[[], Summary]) -> tuple[list[Summary], list[str]]:
    """Call run_once n times. Returns the successful summaries and the error messages of failed runs."""
    summaries, errors = [], []
    for _ in range(n):
        try:
            summaries.append(run_once())
        except Exception as e:  # a failed run is a data point, not a crash
            errors.append(f"{type(e).__name__}: {e}")
    return summaries, errors


METRICS = ("recall", "precision_grounded", "precision_vs_ground_truth", "traceable_share", "judge_mean", "extracted")


def summarise_trials(label: str, scores: list[dict[str, Any]], errors: list[str],
                     summaries: list[Summary], embed: EmbedFn, match_threshold: float) -> dict[str, Any]:
    """Aggregate per-run scores (from step 20/20a) for one configuration."""
    n = len(scores) + len(errors)
    return {
        "config": label,
        "runs": n,
        "schema_valid_rate": round(len(scores) / n, 3) if n else 0.0,
        "errors": errors,
        "metrics": {m: stats([s[m] for s in scores if s.get(m) is not None]) for m in METRICS},
        "requirement_overlap": pairwise_overlap(summaries, embed, match_threshold),
    }
