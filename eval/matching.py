"""Step 20: decide which extracted requirements match which ground-truth requirements.

Rule: compare requirement statements by embedding cosine similarity.
  - similarity >= match_threshold        -> match
  - borderline_threshold <= sim < match  -> ask the judge model "same requirement?" (yes/no)
  - below borderline_threshold           -> no match
Pairs are assigned one to one, most similar first, so one extracted requirement can't
claim two ground-truth items (which would inflate recall).

Embeddings come from Ollama (nomic-embed-text by default). lexical_embed is a
dependency-free bag-of-words fallback for when no embedding model is available; it is
cruder, so results computed with it are labelled as such.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Callable

from rfp_agent.llm import LLMClient

EmbedFn = Callable[[list[str]], list[list[float]]]
JudgeFn = Callable[[str, str], bool]

_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "for", "with", "by", "on", "be", "must", "should",
         "shall", "is", "are", "each", "all", "its", "their", "from", "at", "as", "that", "this", "may"}


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def lexical_embed(texts: list[str]) -> list[list[float]]:
    """Bag-of-words vectors over a shared vocabulary (fallback when no embedding model is available)."""
    bags = [Counter(w for w in _WORD.findall(t.lower()) if w not in _STOP) for t in texts]
    vocab = sorted(set().union(*bags))
    return [[float(bag[w]) for w in vocab] for bag in bags]


def ollama_embed(client, model: str) -> EmbedFn:
    return lambda texts: client.embed(texts, model)


JUDGE_SCHEMA = {"type": "object", "properties": {"same": {"type": "boolean"}}, "required": ["same"]}


def llm_judge_match(client: LLMClient) -> JudgeFn:
    """Borderline pairs: ask the judge model whether two statements state the same requirement."""

    def judge(extracted: str, truth: str) -> bool:
        prompt = (
            "Do these two statements express the same requirement from an RFP? Minor wording differences "
            "and different levels of detail are fine; different obligations are not.\n\n"
            f"A: {extracted}\nB: {truth}\n\nAnswer as JSON: {{\"same\": true}} or {{\"same\": false}}."
        )
        resp = client.chat([{"role": "user", "content": prompt}], format=JUDGE_SCHEMA)
        try:
            return bool(json.loads(resp.content)["same"])
        except (json.JSONDecodeError, KeyError, TypeError):
            return False

    return judge


@dataclass(frozen=True)
class Match:
    extracted_id: str
    truth_id: str
    similarity: float
    decided_by: str  # "embedding" | "judge"


def match_requirements(
    extracted: dict[str, str],
    truth: dict[str, str],
    embed: EmbedFn,
    match_threshold: float,
    borderline_threshold: float,
    judge: JudgeFn | None = None,
) -> list[Match]:
    """`extracted` and `truth` map IDs to statements. Without a judge, borderline pairs don't match."""
    e_ids, t_ids = list(extracted), list(truth)
    if not e_ids or not t_ids:
        return []
    vectors = embed([extracted[i] for i in e_ids] + [truth[i] for i in t_ids])
    ev, tv = vectors[: len(e_ids)], vectors[len(e_ids):]
    pairs = sorted(
        ((cosine(ev[i], tv[j]), e_ids[i], t_ids[j]) for i in range(len(e_ids)) for j in range(len(t_ids))),
        reverse=True,
    )
    used_e, used_t, matches = set(), set(), []
    for sim, e, t in pairs:
        if sim < borderline_threshold:
            break
        if e in used_e or t in used_t:
            continue
        if sim >= match_threshold:
            decided = "embedding"
        elif judge is not None and judge(extracted[e], truth[t]):
            decided = "judge"
        else:
            continue
        used_e.add(e)
        used_t.add(t)
        matches.append(Match(e, t, round(sim, 3), decided))
    return matches
