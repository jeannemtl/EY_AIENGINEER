# Evaluation report

20261221T184804Z · generator `qwen3:8b` · judge `llama3.1:8b` · embeddings `nomic-embed-text` · 3 run(s) per configuration · RFP `inputs/rfp_brief.md` · ground truth `eval/ground_truth.json`

## Quality and cost by configuration

| Config | Valid runs | Recall | Precision (grounded) | Precision (vs GT) | Judge (1-5) | Run overlap | Tokens/run | Wall s/run | Cost/run |
|---|---|---|---|---|---|---|---|---|---|
| full | 100% of 3 | 73% ± 3% | 100% ± 0% | 87% ± 3% | 4.20 ± 0.00 | 0.82 ± 0.13 | 93646 | 1944.0 | $0.0000 |
| no_tools | 0% of 3 | n/a | n/a | n/a | n/a | n/a | 40338 | 792.4 | $0.0000 |
| single_prompt | 0% of 3 | n/a | n/a | n/a | n/a | n/a | 77086 | None | $0.0000 |

Values are mean ± standard deviation across runs. Run overlap is the mean Jaccard overlap of extracted requirements between pairs of runs.

## full

Ground-truth requirements missed most often: GT-F11 (3×), GT-F17 (3×), GT-F18 (3×), GT-F19 (3×), GT-F20 (3×), GT-I01 (3×), GT-I02 (3×), GT-I03 (3×), GT-I04 (3×), GT-F21 (2×)

Runs: 3 · LLM calls: 28 · tool calls: 5 · tokens in/out: 205563/75377 · cost: $0.0000 · wall time per run: 1944.0 s

| Agent | LLM calls | Tokens in | Tokens out | Cost (USD) | p50 ms | p95 ms |
|---|---|---|---|---|---|---|
| extracteur | 10 | 64315 | 35131 | 0.0000 | 231830.9 | 409349.5 |
| architecte | 5 | 27545 | 14944 | 0.0000 | 210857.0 | 227917.5 |
| critique | 13 | 113703 | 25302 | 0.0000 | 86766.1 | 426243.2 |

| Tool | Calls | Failures | p50 ms | p95 ms |
|---|---|---|---|---|
| check_coverage | 3 | 0 | 0.2 | 0.2 |
| validate_risks | 2 | 0 | 1.0 | 1.2 |

| Event | Count |
|---|---|
| format_enforced | 2 |
| format_fallback | 12 |
| run_end | 3 |
| run_start | 3 |
| stage_done | 9 |
| validation_retry | 12 |

## no_tools

Failed runs: StageFailed: extracteur: no valid output after 5 attempts (schema); StageFailed: extracteur: no valid output after 5 attempts (schema); StageFailed: extracteur: no valid output after 5 attempts (schema)

Runs: 3 · LLM calls: 15 · tool calls: 0 · tokens in/out: 90483/30531 · cost: $0.0000 · wall time per run: 792.4 s

| Agent | LLM calls | Tokens in | Tokens out | Cost (USD) | p50 ms | p95 ms |
|---|---|---|---|---|---|---|
| extracteur | 15 | 90483 | 30531 | 0.0000 | 143615.0 | 168333.3 |

| Tool | Calls | Failures | p50 ms | p95 ms |
|---|---|---|---|---|

| Event | Count |
|---|---|
| format_fallback | 15 |
| run_failed | 3 |
| run_start | 3 |
| stage_failed | 3 |
| validation_retry | 12 |

## single_prompt

Failed runs: StageFailed: single_prompt: no valid output after 5 attempts (schema); StageFailed: single_prompt: no valid output after 5 attempts (schema); StageFailed: single_prompt: no valid output after 5 attempts (schema)

Runs: 3 · LLM calls: 15 · tool calls: 0 · tokens in/out: 142845/88413 · cost: $0.0000 · wall time per run: None s

| Agent | LLM calls | Tokens in | Tokens out | Cost (USD) | p50 ms | p95 ms |
|---|---|---|---|---|---|---|
| single_prompt | 15 | 142845 | 88413 | 0.0000 | 485046.5 | 530543.4 |

| Tool | Calls | Failures | p50 ms | p95 ms |
|---|---|---|---|---|

| Event | Count |
|---|---|
| format_fallback | 15 |
| run_start | 3 |
| stage_failed | 3 |
| validation_retry | 12 |

