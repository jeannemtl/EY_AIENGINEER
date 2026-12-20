import re

from rfp_agent.trace import Pricing, Stopwatch, Tracer, new_run_id, read_trace


def test_writes_one_line_per_record_with_run_metadata(tmp_path):
    path = tmp_path / "trace.jsonl"
    with Tracer(path, run_id="r1", model="qwen2.5:7b", pricing=Pricing(1.0, 2.0)) as t:
        t.event(agent="pipeline", event="run_start")
        t.llm_call(agent="extracteur", prompt_version="abc123", input_tokens=1000, output_tokens=500,
                   latency_ms=1234.56, tools_requested=["search_requirements"], iteration=1)
        t.tool_call(agent="extracteur", tool="search_requirements", arguments={"query": "SSO"},
                    latency_ms=0.4, ok=True)
    rows = read_trace(path)
    assert [r["type"] for r in rows] == ["event", "llm_call", "tool_call"]
    assert all(r["run_id"] == "r1" for r in rows)
    llm = rows[1]
    assert llm["model"] == "qwen2.5:7b" and llm["prompt_version"] == "abc123"
    assert llm["cost_usd"] == 0.002  # 1000*1/1e6 + 500*2/1e6
    assert llm["tools_requested"] == ["search_requirements"]


def test_trace_is_flushed_before_close(tmp_path):
    path = tmp_path / "trace.jsonl"
    t = Tracer(path, run_id="r2", model="m")
    t.event(agent="pipeline", event="run_start")
    assert len(read_trace(path)) == 1  # readable while the run is still open
    t.close()


def test_local_model_costs_zero_by_default():
    assert Pricing().cost(10_000, 10_000) == 0.0


def test_run_id_format_and_stopwatch():
    assert re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{6}", new_run_id())
    with Stopwatch() as sw:
        sum(range(1000))
    assert sw.ms >= 0


def _call(t, **kw):
    return t.llm_call(agent="extracteur", prompt_version="v", input_tokens=1, output_tokens=1,
                      latency_ms=1, tools_requested=[], iteration=1, **kw)


def test_debug_mode_writes_messages_joined_by_call_id(tmp_path):
    msgs = [{"role": "user", "content": "Extract requirements"}]
    with Tracer(tmp_path / "trace.jsonl", run_id="r", model="m", debug_path=tmp_path / "messages.jsonl") as t:
        line = _call(t, messages=msgs, response={"content": "{}"})
    debug = read_trace(tmp_path / "messages.jsonl")
    assert debug[0]["call_id"] == line["call_id"]
    assert debug[0]["messages"] == msgs and debug[0]["response"] == {"content": "{}"}
    assert "messages" not in read_trace(tmp_path / "trace.jsonl")[0]  # main trace stays text-free


def test_no_message_text_stored_without_debug_mode(tmp_path):
    with Tracer(tmp_path / "trace.jsonl", run_id="r", model="m") as t:
        assert not t.debug
        _call(t, messages=[{"role": "user", "content": "secret RFP text"}])
    assert "secret RFP text" not in (tmp_path / "trace.jsonl").read_text()
    assert not (tmp_path / "messages.jsonl").exists()
