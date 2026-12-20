import json

from rfp_agent.agent import FORCE_FINAL_NOTE, Agent, AgentSpec
from rfp_agent.config import LoopConfig
from rfp_agent.llm import LLMResponse, ScriptedClient, ToolCall
from rfp_agent.tools import Tool, ToolRegistry
from rfp_agent.trace import Tracer, read_trace

SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
FINAL = LLMResponse(content='{"answer": "done"}', input_tokens=10, output_tokens=5)


def _registry(counter):
    def lookup(section_id):
        counter.append(section_id)
        return {"section_id": section_id, "text": "..."}
    return ToolRegistry([Tool("lookup_section", "Read a section.",
                              {"type": "object", "properties": {"section_id": {"type": "string"}},
                               "required": ["section_id"]}, lookup)])


def _call(sid):
    return LLMResponse(content="", tool_calls=[ToolCall("lookup_section", {"section_id": sid})],
                       input_tokens=10, output_tokens=2)


def _agent(tmp_path, responses, counter, **loop):
    client = ScriptedClient(responses)
    tracer = Tracer(tmp_path / "trace.jsonl", run_id="r", model="m")
    spec = AgentSpec("extracteur", "system prompt", "v1", _registry(counter), SCHEMA)
    return Agent(spec, client, tracer, LoopConfig(**loop)), client, tmp_path / "trace.jsonl"


def test_tool_then_final_answer(tmp_path):
    seen = []
    agent, client, trace = _agent(tmp_path, [_call("4.2"), FINAL], seen)
    r = agent.run("Extract")
    assert json.loads(r.content) == {"answer": "done"}
    assert (r.stop_reason, r.iterations, r.tool_calls) == ("final", 2, 1)
    assert seen == ["4.2"]
    assert client.requests[0]["tools"] and client.requests[0]["format"] is None  # no schema while tools offered
    assert client.requests[1]["messages"][-1] == {"role": "tool", "tool_name": "lookup_section",
                                                 "content": '{"section_id": "4.2", "text": "..."}'}
    types = [row["type"] for row in read_trace(trace)]
    assert types == ["llm_call", "tool_call", "llm_call"]
    assert r.input_tokens == 20 and r.output_tokens == 7


def test_max_iterations_forces_final_turn_without_tools(tmp_path):
    seen = []
    agent, client, trace = _agent(tmp_path, [_call("1"), _call("2"), FINAL], seen, max_iterations=3)
    r = agent.run("Extract")
    assert r.stop_reason == "max_iterations" and r.iterations == 3
    last = client.requests[-1]
    assert last["tools"] is None and last["format"] == SCHEMA
    events = [row for row in read_trace(trace) if row["type"] == "event"]
    assert events[0]["event"] == "loop_cutoff" and events[0]["reason"] == "max_iterations"


def test_tool_budget_exhausted(tmp_path):
    seen = []
    two_calls = LLMResponse(content="", tool_calls=[ToolCall("lookup_section", {"section_id": "1"}),
                                                    ToolCall("lookup_section", {"section_id": "2"})])
    agent, client, trace = _agent(tmp_path, [two_calls, FINAL], seen, max_tool_calls=1)
    r = agent.run("Extract")
    assert seen == ["1"] and r.stop_reason == "max_tool_calls"
    assert client.requests[1]["messages"][-1]["content"] == FORCE_FINAL_NOTE
    assert client.requests[1]["tools"] is None and client.requests[1]["format"] == SCHEMA


def test_repeated_identical_call_is_not_rerun(tmp_path):
    seen = []
    agent, client, trace = _agent(tmp_path, [_call("3.2"), _call("3.2"), FINAL], seen)
    agent.run("Extract")
    assert seen == ["3.2"]
    assert "already called" in client.requests[2]["messages"][-1]["content"]
    assert any(row.get("event") == "repeated_tool_call" for row in read_trace(trace))


def test_prose_answer_gets_one_constrained_reask(tmp_path):
    agent, client, trace = _agent(tmp_path, [LLMResponse(content="Here are the requirements..."), FINAL], [])
    r = agent.run("Extract")
    assert json.loads(r.content) == {"answer": "done"}
    assert client.requests[1]["format"] == SCHEMA and client.requests[1]["tools"] is None
    assert any(row.get("event") == "format_enforced" for row in read_trace(trace))


def test_tools_disabled_baseline_never_offers_tools(tmp_path):
    agent, client, _ = _agent(tmp_path, [FINAL], [], tools_enabled=False)
    r = agent.run("Extract")
    assert client.requests[0]["tools"] is None and client.requests[0]["format"] == SCHEMA
    assert r.tool_calls == 0


def test_bad_tool_call_is_fed_back_and_loop_continues(tmp_path):
    bad = LLMResponse(content="", tool_calls=[ToolCall("lookup_section", {"sid": "1"})])
    agent, client, trace = _agent(tmp_path, [bad, FINAL], [])
    r = agent.run("Extract")
    assert r.stop_reason == "final"
    assert "missing required argument" in client.requests[1]["messages"][-1]["content"]
    tool_rows = [row for row in read_trace(trace) if row["type"] == "tool_call"]
    assert tool_rows[0]["ok"] is False
