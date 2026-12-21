import json

from eval.harness import run_harness
from rfp_agent.config import Config
from rfp_agent.llm import LLMResponse, ScriptedClient
from tests.test_judge import _scores
from tests.test_pipeline import APPROACH, REQS, RISKS


def test_harness_runs_configs_scores_and_writes_report(tmp_path):
    # full: 3 calls per run; single_prompt: 1 call per run; 2 runs each, second single_prompt run fails.
    full = [LLMResponse(content=json.dumps(x), input_tokens=100, output_tokens=20) for x in (REQS, APPROACH, RISKS)]
    single = LLMResponse(content=json.dumps({"requirements": REQS, "approach": APPROACH, "risks": RISKS}))
    gen = ScriptedClient(full * 2 + [single] + [LLMResponse(content="{}")] * 3, model="qwen3:8b")
    judge = ScriptedClient([_scores()] * 50, model="llama3.1:8b")  # rubric calls plus any borderline-match calls
    out = run_harness(Config().override("loop", check_nudge=False), n_runs=2, config_names=("full", "single_prompt"), client=gen, judge_client=judge,
                      results_root=str(tmp_path))
    results = json.loads((out / "results.json").read_text())
    full_s, single_s = results["configs"]["full"]["summary"], results["configs"]["single_prompt"]["summary"]
    assert full_s["schema_valid_rate"] == 1.0 and single_s["schema_valid_rate"] == 0.5
    assert full_s["metrics"]["recall"]["std"] == 0.0 and full_s["requirement_overlap"]["overlap"]["mean"] == 1.0
    assert full_s["metrics"]["judge_mean"]["mean"] == 4.0
    assert results["embeddings"].startswith("lexical")  # scripted judge has no embed()
    assert results["configs"]["full"]["observability"]["totals"]["llm_calls"] == 6
    report = (out / "report.md").read_text()
    assert "| full | 100% of 2 |" in report and "| single_prompt | 50% of 2 |" in report
    assert "missed most often" in report and "| extracteur |" in report


def test_harness_evaluates_the_rfp_named_by_the_ground_truth(tmp_path):
    rfp = tmp_path / "other_rfp.md"
    rfp.write_text(open("inputs/rfp_brief.md").read())  # same content, different file
    gt = json.loads(open("eval/ground_truth.json").read())
    gt["rfp"] = str(rfp)
    gt_path = tmp_path / "gt.json"
    gt_path.write_text(json.dumps(gt))
    gen = ScriptedClient([LLMResponse(content=json.dumps(x)) for x in (REQS, APPROACH, RISKS)])
    out = run_harness(Config().override("loop", check_nudge=False), n_runs=1, config_names=("full",), use_judge=False, client=gen,
                      judge_client=ScriptedClient([]), results_root=str(tmp_path / "res"),
                      ground_truth_path=str(gt_path))
    results = json.loads((out / "results.json").read_text())
    assert results["rfp"] == str(rfp)
    summary_file = next((out / "runs" / "full" / "runs").glob("*/summary.json"))
    assert json.loads(summary_file.read_text())["source"] == str(rfp)
    assert f"RFP `{rfp}`" in (out / "report.md").read_text()
