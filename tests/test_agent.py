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


class _FormatFlakyClient:
    """Fails schema-constrained calls with a server error; optionally fails JSON mode too."""

    def __init__(self, fail_json=False):
        self.model, self.fail_json, self.formats = "m", fail_json, []

    def chat(self, messages, tools=None, format=None):
        from rfp_agent.llm import LLMError
        self.formats.append(format)
        if isinstance(format, dict) or (format == "json" and self.fail_json):
            raise LLMError("Ollama /api/chat returned HTTP 500: failed to load model vocabulary required for format")
        return LLMResponse(content='{"answer": "done"}' if format == "json" else "prose answer")


def test_constrained_call_falls_back_to_json_mode(tmp_path):
    client = _FormatFlakyClient()
    tracer = Tracer(tmp_path / "t.jsonl", run_id="r", model="m")
    agent = Agent(AgentSpec("architecte", "sys", "v1", ToolRegistry(), SCHEMA), client, tracer, LoopConfig())
    r = agent.run("Design", force_final=True)
    assert json.loads(r.content) == {"answer": "done"}
    assert client.formats == [SCHEMA, "json"]
    events = [row for row in read_trace(tmp_path / "t.jsonl") if row["type"] == "event"]
    assert [(e["event"], e["failed_format"]) for e in events] == [("format_fallback", "schema")]


def test_constrained_call_gives_up_without_crashing(tmp_path):
    client = _FormatFlakyClient(fail_json=True)
    tracer = Tracer(tmp_path / "t.jsonl", run_id="r", model="m")
    agent = Agent(AgentSpec("architecte", "sys", "v1", ToolRegistry(), SCHEMA), client, tracer, LoopConfig())
    r = agent.run("Design", force_final=True)
    assert r.content == ""  # the stage will see invalid JSON and retry
    events = [e for e in read_trace(tmp_path / "t.jsonl") if e["type"] == "event"]
    assert [(e["event"], e["failed_format"]) for e in events] == [("format_fallback", "schema"), ("format_fallback", "json")]
    assert client.formats == [SCHEMA, "json"]  # no extra re-ask after giving up


def test_force_final_skips_tools(tmp_path):
    agent, client, _ = _agent(tmp_path, [FINAL], [])
    agent.run("Fix your JSON", force_final=True)
    assert client.requests[0]["tools"] is None and client.requests[0]["format"] == SCHEMA


def _checked_agent(tmp_path, responses, counter, **loop):
    client = ScriptedClient(responses)
    tracer = Tracer(tmp_path / "trace.jsonl", run_id="r", model="m")
    spec = AgentSpec("extracteur", "system prompt", "v1", _registry(counter), SCHEMA, check_tool="lookup_section")
    return Agent(spec, client, tracer, LoopConfig(**{"check_nudge": True, **loop})), client, tmp_path / "trace.jsonl"


def test_answer_without_check_tool_gets_one_nudge(tmp_path):
    seen = []
    agent, client, trace = _checked_agent(tmp_path, [FINAL, _call("2.1"), FINAL], seen)
    r = agent.run("Extract")
    assert json.loads(r.content) == {"answer": "done"} and r.tool_calls == 1 and seen == ["2.1"]
    assert "call lookup_section" in client.requests[1]["messages"][-1]["content"]
    assert client.requests[1]["tools"]  # tools still offered after the nudge
    assert [e["event"] for e in read_trace(trace) if e["type"] == "event"] == ["tool_nudge"]


def test_nudge_is_sent_only_once(tmp_path):
    agent, client, trace = _checked_agent(tmp_path, [FINAL, FINAL], [])
    r = agent.run("Extract")
    assert json.loads(r.content) == {"answer": "done"} and len(client.requests) == 2


def test_no_nudge_when_check_tool_was_called(tmp_path):
    agent, client, trace = _checked_agent(tmp_path, [_call("1"), FINAL], [])
    agent.run("Extract")
    assert len(client.requests) == 2
    assert not [e for e in read_trace(trace) if e["type"] == "event"]


def test_no_nudge_when_tools_are_disabled(tmp_path):
    agent, client, trace = _checked_agent(tmp_path, [FINAL], [], tools_enabled=False)
    agent.run("Extract")
    assert len(client.requests) == 1
