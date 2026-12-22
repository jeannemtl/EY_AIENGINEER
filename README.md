# EY_AIENGINEER: RFP agent

An agentic workflow that reads an RFP brief and produces a structured solution summary
(**requirements, approach, risks**), with an offline evaluation harness and trace-based
observability (tokens, latency, cost). Runs fully locally on [Ollama](https://ollama.com).

**Demo (5 min):** [RFP Agent code walkthrough on YouTube](https://www.youtube.com/watch?v=79pCsZ0t_3Y)

## How it works

```mermaid
flowchart TD
    A["RFP brief<br/>inputs/rfp_brief.md"] --> B["Split into numbered sections"]
    B --> E["<b>1. Extracteur</b><br/>finds the requirements<br/><i>tools: search_rfp, lookup_section,<br/>validate_requirements</i>"]
    E -->|"requirements, each with a checked quote"| R["<b>2. Architecte</b><br/>designs the solution<br/><i>tools: search_rfp, lookup_section,<br/>find_uncovered_requirements</i>"]
    R -->|"approach covering every requirement"| C["<b>3. Critique</b><br/>finds the risks<br/><i>tools: check_coverage, validate_risks,<br/>search_rfp, lookup_section</i>"]
    C -->|"blocking gaps: revise once"| R
    C -->|"no blocking gaps"| M["Merge (plain Python)<br/>ranks risks"]
    M --> O["outputs/runs/RUN_ID/<br/>summary.md, summary.json,<br/>trace.jsonl, config.json"]
```

Every arrow between agents is checked in code: the output must match its schema, and quotes and IDs
must exist. A failed check is sent back to the same agent to fix, up to the retry limit.

- **One hand-written agent loop**, used three times with different prompts, tools and
  output schemas (`rfp_agent/agent.py`). The model decides when to call tools; the loop
  runs them and stops at a final answer or a cap (iterations, tool calls, repeated calls).
- **Validated JSON contracts** between agents (`rfp_agent/schemas.py`). A failure is fed
  back to the same agent for a bounded retry of that stage only (`rfp_agent/stage.py`).
- **Grounding in plain Python**: every requirement quotes its RFP section word for word,
  checked by code (`rfp_agent/grounding.py`); RFP sentences with "must/shall/should"
  that nothing covers are flagged back to the Extracteur.
- **Critic loop**: the Critique's blocking gaps send the approach back to the Architecte
  once (`rfp_agent/pipeline.py`).
- **Traceability**: every requirement, component and risk chains back to an RFP quote
  (`rfp-agent explain`).
- **Trace**: every LLM call, tool call and control decision is one line in `trace.jsonl`.

Why it is built this way, and every failure seen in real runs with its fix: [DECISIONS.md](DECISIONS.md).

## How to run

Requirements: Python 3.11 or newer (tested on 3.13; the python3 built into macOS is 3.9, which is too old), and about 8 GB of free memory for an 8B model.

Steps 1 to 6 run everything from the command line, with no dashboard. Step 7 adds the optional dashboard,
which only shows the same results as charts.

**1. Install Ollama**, which runs the models locally: download it from
[ollama.com/download](https://ollama.com/download) and open it. It runs in the background
(or start it with `ollama serve`).

**2. Download the three models** (about 10 GB in total): the generator, a judge from a
different model family, and an embedding model for the evaluation.

```bash
ollama pull qwen3:8b
ollama pull llama3.1:8b
ollama pull nomic-embed-text
```

**3. Get the code and install it** with the exact pinned versions:

```bash
git clone https://github.com/jeannemtl/EY_AIENGINEER.git
cd EY_AIENGINEER
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.lock
pip install -e . --no-deps
pytest -q                          # all tests pass; no model needed
```

**4. Run the agents once on the RFP.** On a laptop with qwen3:8b a run takes about 30 to 45 minutes,
so start it in a normal terminal, not in a tool that stops long commands:

```bash
rfp-agent run                                   # uses inputs/rfp_brief.md
rfp-agent run --input path/to/rfp.md --debug    # any other RFP, saving full prompts and responses
```

It prints the run folder at the end. Open `outputs/runs/<run_id>/summary.md` to read the result.
To see a result without running anything, read [outputs/sample/summary.md](outputs/sample/summary.md)
(run 2680b3: 41 requirements, 18 components, 41 of 41 mapped, 30 risks).

**5. Look inside the run** (or try it now on the committed sample, `outputs/sample`):

```bash
rfp-agent trace outputs/runs/<run_id>          # tokens, latency, cost per agent and tool
rfp-agent explain outputs/runs/<run_id> R-01   # how a risk traces back to the RFP
```

**6. Run the evaluation**, small first:

```bash
rfp-agent eval --configs full --runs 1 --no-judge   # quick check: one full run, about 40 minutes
rfp-agent eval --runs 3                              # full comparison: 3 configurations x 3 runs (overnight on 8B)
```

The report is written to `eval/results/<timestamp>/report.md`.

**7. Optional: open the dashboard** to see the eval results and any run's trace as charts.
It only reads files, so it works on the committed sample results without running anything.
It adds nothing new. Without it, `rfp-agent run` already writes every result to `outputs/runs/<run_id>/`
(table below), and `rfp-agent eval` writes `eval/results/<timestamp>/report.md`.

```bash
pip install streamlit==1.69.0
streamlit run dashboard.py                      # opens http://localhost:8501
```

If a run fails, rerun it with `--debug`: `messages.jsonl` in the run folder then holds
every prompt and response, and `trace.jsonl` shows where it stopped.

Each run writes `outputs/runs/<run_id>/`:

| File | What it is |
|---|---|
| `summary.json` | the structured solution summary (the real output) |
| `summary.md` | the same, readable: requirements, coverage table, ranked risks, client questions |
| `trace.jsonl` | one line per LLM call, tool call and event |
| `config.json` | the exact settings used |
| `messages.jsonl` | full prompts and responses (`--debug` only) |

## Observability

```bash
rfp-agent trace outputs/runs/<run_id>       # tokens, latency p50/p95, cost per agent and tool
rfp-agent explain outputs/runs/<run_id> R-01  # how a claim traces back to the RFP
```

Cost is $0 on local Ollama; set a hosted model's price in `[pricing]` to report a shadow cost.

The same numbers are shown as charts in the Streamlit dashboard (`streamlit run dashboard.py`, see How to run, step 7).

Sample, `rfp-agent trace outputs/sample` (run 2680b3, qwen3:8b on a laptop): 8 LLM calls and 3 tool calls,
68,639 tokens in and 32,605 out, $0.00, 42 minutes wall time. Two `validation_retry` and two `format_fallback`
events (the Ollama 500 on schema mode, absorbed).

| Agent | LLM calls | Tokens in | Tokens out | p50 s | p95 s |
|---|---|---|---|---|---|
| extracteur | 2 | 10,729 | 10,089 | 290 | 411 |
| architecte | 1 | 4,561 | 3,390 | 242 | 242 |
| critique | 5 | 53,349 | 19,126 | 419 | 424 |

The 3-run eval (`eval/results/20261221T184804Z/report.md`), full pipeline: 28 LLM calls and 5 tool calls
(check_coverage 3, validate_risks 2, no failures) over 3 runs, about 93,600 tokens and 32 minutes per run, $0.
The Extracteur had the slowest calls (p50 3.9 min); the Critique made the most (13). Twelve `format_fallback`
and twelve `validation_retry` events were absorbed without a failed run.

## Evaluation

```bash
rfp-agent eval --runs 3            # full pipeline vs no-tools vs single-prompt baselines
rfp-agent eval --configs full --no-judge --runs 1   # quick check
rfp-agent calibrate                # judge vs your hand scores (fill eval/calibration/hand_scores.json first)
```

The harness writes `eval/results/<timestamp>/report.md` and `results.json`:

- **recall** against a drafted ground truth (`eval/ground_truth.json`, 44 requirements),
  matched by embedding similarity with an LLM tie-break for borderline pairs, one to one;
- **precision**, both grounded (quote found in the RFP) and against the ground truth;
- **LLM-as-judge** scores on a fixed rubric (`prompts/judge.md`), from a different model
  family (it can be checked against your own scores with `rfp-agent calibrate`; not done yet);
- **variance** across repeat runs, in scores and in requirement overlap between runs;
- **baselines**: the same pipeline without tools, and a single prompt with no agents;
- **traceable share**, schema-validity rate, and the token/latency/cost tables per configuration.

Sample result, [`eval/results/20261221T184804Z/report.md`](eval/results/20261221T184804Z/report.md)
(3 runs per configuration, judge on, qwen3:8b; values are mean ± standard deviation):

| Config | Valid runs | Recall | Precision (grounded) | Precision (vs GT) | Judge (1-5) | Run overlap | Tokens/run | Wall/run |
|---|---|---|---|---|---|---|---|---|
| full pipeline | 3 of 3 | 73% ± 3% | 100% ± 0% | 87% ± 3% | 4.20 ± 0.00 | 0.82 ± 0.13 | 93,646 | 32 min |
| no tools | 0 of 3 | n/a | n/a | n/a | n/a | n/a | 40,338 | 13 min |
| single prompt | 0 of 3 | n/a | n/a | n/a | n/a | n/a | 77,086 | n/a |

- The full pipeline produced a valid summary in every run, with no invented requirements.
- Both baselines failed every run at the schema check.
- Every run missed the same 9 items: the 4 implicit requirements and 5 functional ones.

To evaluate another RFP, write its answer key (same format, naming the RFP in `"rfp"`)
and run `rfp-agent eval --ground-truth eval/ground_truth_<name>.json`.

## Configuration

Everything tunable is in `config.toml`: models, temperature, seed, `num_ctx`, the output cap per reply
(`max_output_tokens`), timeout, loop caps, the optional check-tool request (`check_nudge`), retry limit, revision rounds, matching thresholds, pricing, debug. Unknown keys are
rejected so a typo can't silently fall back to a default.

## Tests

```bash
pytest -q
```

Every layer is tested on its own: section parsing, trace, config, tool registry, Ollama
client (against a fake local server), agent loop and caps, schemas, grounding, stage
retries, each agent, revision round, merge, metrics, judge, variance, baselines, trace
tables, harness and traceability. Agents are tested with a scripted fake model, so the
suite needs no LLM and runs in a few seconds.

## Repository map

| Path | Contents |
|---|---|
| [`rfp_agent/`](rfp_agent/) | the app: loader, sections, trace, config, llm, tools, agent, stage, schemas, grounding, the three agents, pipeline, merge, traceability, cli |
| [`prompts/`](prompts/) | the agents' and judge's prompts, plus [`NOTES.md`](prompts/NOTES.md) on why they work |
| [`eval/`](eval/) | ground truth, matching, metrics, judge and calibration, variance, baselines, trace tables, harness |
| [`outputs/sample/`](outputs/sample/) | a sample result: [summary.md](outputs/sample/summary.md) and [summary.json](outputs/sample/summary.json) from run 2680b3 |
| [`inputs/`](inputs/) | the RFP brief (synthetic, see [ASSUMPTIONS.md](ASSUMPTIONS.md)) |
| [`dashboard.py`](dashboard.py) | optional Streamlit dashboard over eval results and traces |
| [`tests/`](tests/) | unit and end-to-end tests |
| [DECISIONS.md](DECISIONS.md) | trade-offs, failure modes and fixes |
| [ASSUMPTIONS.md](ASSUMPTIONS.md) | assumptions about the input, model and ground truth |
| [TIME_LOG.md](TIME_LOG.md) | roughly how long each part took |

## Brief deliverables

| Deliverable | Where |
|---|---|
| Working app | [`rfp_agent/`](rfp_agent/), run instructions in [How to run](#how-to-run) |
| Prompt assets with notes | [`prompts/`](prompts/), [`prompts/NOTES.md`](prompts/NOTES.md) |
| Evaluation harness | [`eval/`](eval/), answer key [`eval/ground_truth.json`](eval/ground_truth.json) |
| Sample eval results | [`eval/results/20261221T184804Z/report.md`](eval/results/20261221T184804Z/report.md) (3 runs per configuration) |
| Sample output | [`outputs/sample/summary.md`](outputs/sample/summary.md), [`summary.json`](outputs/sample/summary.json) |
| Observability | [`outputs/sample/trace.jsonl`](outputs/sample/trace.jsonl), see [Observability](#observability) |
| DECISIONS.md | [DECISIONS.md](DECISIONS.md) |
| ASSUMPTIONS.md | [ASSUMPTIONS.md](ASSUMPTIONS.md) |
| Time log | [TIME_LOG.md](TIME_LOG.md) |
| Demo (5 min) | [YouTube: RFP Agent code walkthrough](https://www.youtube.com/watch?v=79pCsZ0t_3Y) |
