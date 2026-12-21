import json

from eval.trace_stats import aggregate, aggregate_paths, percentile, to_markdown
from rfp_agent.cli import main
from rfp_agent.config import Config
from rfp_agent.llm import LLMResponse, ScriptedClient, ToolCall
from rfp_agent.pipeline import run_pipeline
from rfp_agent.trace import Pricing, Tracer, read_trace
from tests.test_pipeline import APPROACH, REQS, RISKS


def test_percentile_nearest_rank():
    assert percentile([10, 20, 30, 40], 50) == 20 and percentile([10, 20, 30, 40], 95) == 40
    assert percentile([], 50) == 0.0


def test_aggregate_per_agent_tool_and_events(tmp_path):
    with Tracer(tmp_path / "t.jsonl", "r1", "m", Pricing(1.0, 2.0)) as t:
        t.event(agent="pipeline", event="run_start")
        for lat in (100, 300):
            t.llm_call(agent="extracteur", prompt_version="v", input_tokens=1000, output_tokens=100,
                       latency_ms=lat, tools_requested=[], iteration=1)
        t.tool_call(agent="extracteur", tool="search_rfp", arguments={}, latency_ms=2, ok=True)
        t.tool_call(agent="extracteur", tool="search_rfp", arguments={}, latency_ms=4, ok=False, error="x")
        t.event(agent="extracteur", event="validation_retry")
        t.event(agent="pipeline", event="run_end")
    s = aggregate(read_trace(tmp_path / "t.jsonl"))
    ex = s["agents"]["extracteur"]
    assert (ex["llm_calls"], ex["input_tokens"], ex["output_tokens"]) == (2, 2000, 200)
    assert ex["cost_usd"] == 0.0024 and ex["p50_ms"] == 100 and ex["p95_ms"] == 300
    assert s["tools"]["search_rfp"] == {"calls": 2, "failures": 1, "p50_ms": 2, "p95_ms": 4, "max_ms": 4}
    assert s["events"]["validation_retry"] == 1 and s["runs"] == 1
    assert s["totals"]["wall_time_s_per_run"] is not None
    md = to_markdown(s)
    assert "| extracteur | 2 | 2000 | 200 |" in md and "| search_rfp | 2 | 1 |" in md


def test_cli_trace_on_a_real_run_folder(tmp_path, capsys):
    client = ScriptedClient(
        [LLMResponse(content="", tool_calls=[ToolCall("search_rfp", {"query": "SOC 2"})], input_tokens=50)]
        + [LLMResponse(content=json.dumps(x), input_tokens=100, output_tokens=40) for x in (REQS, APPROACH, RISKS)])
    _, run_dir = run_pipeline(Config().override("loop", check_nudge=False), client=client, out_root=str(tmp_path))
    assert aggregate_paths([run_dir])["totals"]["llm_calls"] == 4
    assert main(["trace", str(run_dir)]) == 0
    assert "| critique |" in capsys.readouterr().out
