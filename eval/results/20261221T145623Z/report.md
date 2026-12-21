# Evaluation report

20261221T145623Z · generator `qwen3:8b` · judge `None` · embeddings `nomic-embed-text` · 1 run(s) per configuration · RFP `inputs/rfp_brief.md` · ground truth `eval/ground_truth.json`

## Quality and cost by configuration

| Config | Valid runs | Recall | Precision (grounded) | Precision (vs GT) | Judge (1-5) | Run overlap | Tokens/run | Wall s/run | Cost/run |
|---|---|---|---|---|---|---|---|---|---|
| full | 100% of 1 | 77% ± 0% | 100% ± 0% | 83% ± 0% | n/a | n/a | 101244 | 2498.3 | $0.0000 |

Values are mean ± standard deviation across runs. Run overlap is the mean Jaccard overlap of extracted requirements between pairs of runs.

## full

Ground-truth requirements missed most often: GT-F03 (1×), GT-F11 (1×), GT-F17 (1×), GT-F18 (1×), GT-F19 (1×), GT-F20 (1×), GT-I01 (1×), GT-I02 (1×), GT-I03 (1×), GT-I04 (1×)

Runs: 1 · LLM calls: 8 · tool calls: 3 · tokens in/out: 68639/32605 · cost: $0.0000 · wall time per run: 2498.3 s

| Agent | LLM calls | Tokens in | Tokens out | Cost (USD) | p50 ms | p95 ms |
|---|---|---|---|---|---|---|
| extracteur | 2 | 10729 | 10089 | 0.0000 | 285161.7 | 401240.8 |
| architecte | 1 | 4561 | 3390 | 0.0000 | 234664.0 | 234664.0 |
| critique | 5 | 53349 | 19126 | 0.0000 | 410966.9 | 427743.5 |

| Tool | Calls | Failures | p50 ms | p95 ms |
|---|---|---|---|---|
| check_coverage | 1 | 0 | 0.1 | 0.1 |
| validate_risks | 2 | 0 | 0.5 | 1.1 |

| Event | Count |
|---|---|
| format_fallback | 2 |
| run_end | 1 |
| run_start | 1 |
| stage_done | 3 |
| validation_retry | 2 |

