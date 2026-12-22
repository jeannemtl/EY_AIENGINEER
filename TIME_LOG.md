# Time log

All times are Eastern (EST), 20 to 22 December 2026. Build times come from git commits; run times come from
each run's `trace.jsonl`. Every run was local Ollama, so every run cost $0.

## Summary

| Phase | When | Time |
|---|---|---|
| 1. Plan | 00:32 to 00:41 and 14:16 to 14:23, 20 Dec | about 1 h 45 min (15 min recorded, 1 h 30 min offline, author's estimate) |
| 2. Build steps 0 to 27 | 14:23 to 15:38, 20 Dec | 1 h 15 min |
| 3. First real runs, fixes, first success | 15:38 to 19:50, 20 Dec | about 4 h 10 min |
| 4. First eval attempt and more fixes | 19:50, 20 Dec, to 00:45, 21 Dec | about 5 h |
| 5. Fixes, second and third successes | 08:00 to 09:40, 21 Dec | about 1 h 40 min |
| 6. Documentation and eval sanity pass | 09:40 to 11:36, 21 Dec | about 2 h |
| 7. Demo link and README updates | 11:36 to 13:41, 21 Dec | about 2 h |
| 8. Consistency eval and diagnostic | 13:48 to 18:19, 21 Dec | about 4 h 30 min, mostly machine time |
| 9. Streamlit dashboard (optional) | 18:35 to 18:43, 21 Dec, and 08:30, 22 Dec | about 10 min |
| **Total** | 14:23, 20 Dec, to 18:43, 21 Dec | **about 22 h 30 min** (the overnight gap not counted) |

- The build took 1 h 15 min of commits because each step was drafted with Claude as a coding assistant and committed as soon as I reviewed and approved it.
- Most of the time after the build was spent waiting on runs: one full run takes 35 to 45 minutes on a laptop with qwen3:8b.
- About 11 h 35 min of the total was machine time waiting on runs: about 7 h 20 min before the consistency eval, which added 4 h 17 min. The token spend across all runs is about 2 million tokens (1.4 million before the consistency eval, which used about 630,000).

## 1. Plan, 20 December

- 00:32 to 00:41: the 24-step architecture was written as declarative statements in a separate Claude session.
- 14:16 to 14:23: the plan was reviewed against the brief in this project, and the revised plan added loop caps, anchor checks, tools for every agent, a revision round, baselines and the missing deliverables.
- About 1 h 30 min of reading the brief and designing the architecture was done offline (author's estimate).

## 2. Build, 20 December

- 14:23 to 14:49: steps 0 to 5. Scaffold, loader, section index, tracer, config, tool registry, LLM client and agent loop.
- 14:53 to 15:01: steps 9, 9a and 10. Requirements contract, anchor check, stage runner with retries.
- 15:03 to 15:14: steps 6 to 18. The Extracteur, Architecte and Critique, the revision round, merge and the pipeline.
- 15:17 to 15:30: steps 19 to 23. Ground truth, metrics, judge, variance, baselines, trace statistics, eval harness.
- 15:32 to 15:38: steps 24 to 27. Traceability, prompt notes, pinned dependencies, README.
- All tests passed at every step. The code had only met a scripted stand-in model at this point.

## 3 to 5. Real runs

Each failed run exposed one cause, and each cause got one fix before the next run.

| Run | Start | Duration | Result | Fix |
|---|---|---|---|---|
| 384aa1 (and eeeee5) | 20 Dec, afternoon | n/a | Failed: inconsistent component IDs, undefined components | Two-digit IDs in the prompt; ID normalisation in code; undefined components forbidden (16:25 to 16:27) |
| 4bcacc | 20 Dec | 22 min | Failed: Architecte call passed the 300 s timeout | Timeout raised to 1200 s (16:51) |
| 2fee60 | 20 Dec | 19 min | Failed: intermittent Ollama HTTP 500 | Backoff and a fallback from schema to plain JSON (18:31) |
| 6345b5 | 18:32, 20 Dec | 41 min | Failed: Critique used an invented `concerns` field | Critique prompt names the citation fields (19:15) |
| **ef433e** | 19:16, 20 Dec | 34 min | **First success**: 35 requirements, 16 components, 10 risks | Coverage-shape example added to the prompt (19:38) |
| eval 22bf51 | 20:27, 20 Dec | 2 h 5 min | Failed: first live revision round, then the Critique re-review never returned | Output capped at 8,192 tokens; timeouts not retried (22:41) |
| ab3cb5 | 20 Dec | 7 min | Stopped: killed by a launch mistake | None needed |
| a85c6f | 22:57, 20 Dec | 1 h 47 min | Failed: one over-long rationale on all 5 attempts | Over-long text trimmed in code; check-tool request off (08:00, 21 Dec) |
| **3393ce** | 21 Dec, morning | 40 min | **Second success**: 41 requirements, 18 components, 34 of 41 mapped | Empty coverage filled from component names (08:31); technical requirements need coverage (08:44) |
| 5 launches | 21 Dec, morning | under 7 min | Stopped at start: killed by foreground launches | Launch in the background |
| **2680b3** | 08:57, 21 Dec | 42 min | **Third success**: 41 of 41 mapped, Architecte passed first try | None needed |
| eval 7971c0 | 09:56, 21 Dec | 42 min | Eval sanity pass: 1 run, recall 77%, grounded precision 100% | None needed |
| eval 184804Z | 13:48, 21 Dec | 4 h 17 min | **Consistency eval**: full pipeline valid 3 of 3, recall 73% ± 3%, judge 4.20; both baselines failed 3 of 3 | None needed |
| 8b9bab (debug, no tools) | 18:05, 21 Dec | under 15 min | Diagnostic: failed on two anchors over 300 characters | Recorded in DECISIONS.md; no fix |

## 6 to 8. Documentation, demo and consistency eval, 21 December

- 09:59: DECISIONS.md pushed.
- 10:25: ASSUMPTIONS.md pushed.
- 10:33 to 11:36: TIME_LOG.md, README diagram, eval sample result, sample output and trace pushed.
- 13:33 to 13:41: demo video linked, deliverables linked, prompt notes simplified, ground-truth assumption made explicit.
- 18:08 to 18:19: 3-run eval report, README results table and DECISIONS rows on the baseline failures pushed.

## 9. Streamlit dashboard, 21 and 22 December

- 18:35 to 18:43, 21 Dec: `dashboard.py` and its README step pushed. It reads eval results and traces and makes no model calls.
- 08:30, 22 Dec: the dashboard skips leftover `_partial_` eval folders.
