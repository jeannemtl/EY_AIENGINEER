import json

import pytest
from pydantic import BaseModel

from rfp_agent.agent import Agent, AgentSpec
from rfp_agent.config import LoopConfig
from rfp_agent.llm import LLMResponse, ScriptedClient
from rfp_agent.stage import StageFailed, parse_json, run_stage
from rfp_agent.trace import Tracer, read_trace


class Answer(BaseModel):
    count: int


def _setup(tmp_path, contents):
    client = ScriptedClient([LLMResponse(content=c) for c in contents])
    tracer = Tracer(tmp_path / "t.jsonl", run_id="r", model="m")
    agent = Agent(AgentSpec("extracteur", "sys", "v1", output_schema=Answer.model_json_schema()),
                  client, tracer, LoopConfig())
    return agent, client, tmp_path / "t.jsonl"


def _events(path):
    return [(r["event"], r.get("problem")) for r in read_trace(path) if r["type"] == "event"]


def test_valid_first_time(tmp_path):
    agent, _, trace = _setup(tmp_path, ['{"count": 3}'])
    r = run_stage(agent, "go", Answer, max_retries=2)
    assert r.output.count == 3 and r.attempts == 1 and _events(trace) == []


def test_schema_error_is_fed_back_in_same_conversation(tmp_path):
    agent, client, trace = _setup(tmp_path, ['{"count": "many"}', '{"count": 4}'])
    r = run_stage(agent, "go", Answer, max_retries=2)
    assert r.output.count == 4 and r.attempts == 2
    retry_msgs = client.requests[1]["messages"]
    assert retry_msgs[0]["role"] == "system" and retry_msgs[1]["content"] == "go"  # same conversation
    assert "count" in retry_msgs[-1]["content"] and "schema" in retry_msgs[-1]["content"]
    assert _events(trace) == [("validation_retry", "schema")]


def test_gives_up_after_max_retries(tmp_path):
    agent, _, trace = _setup(tmp_path, ["{}", "{}", "{}"])
    with pytest.raises(StageFailed, match="3 attempts"):
        run_stage(agent, "go", Answer, max_retries=2)
    assert _events(trace)[-1] == ("stage_failed", "schema")


def test_extra_check_retries_then_returns_unresolved(tmp_path):
    agent, client, trace = _setup(tmp_path, ['{"count": 1}', '{"count": 1}'])
    check = lambda a: None if a.count > 1 else "count must be above 1"
    r = run_stage(agent, "go", Answer, max_retries=1, check=check)
    assert r.unresolved == "count must be above 1" and r.attempts == 2
    assert "count must be above 1" in client.requests[1]["messages"][-1]["content"]
    assert [e for e, _ in _events(trace)] == ["validation_retry", "stage_unresolved"]


def test_parse_json_tolerates_fences_and_surrounding_text():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Here you go: {"a": 1} hope that helps') == {"a": 1}
    with pytest.raises(json.JSONDecodeError):
        parse_json("no json here")


def _tool_setup(tmp_path, contents):
    from rfp_agent.tools import Tool, ToolRegistry
    client = ScriptedClient([LLMResponse(content=c) for c in contents])
    tracer = Tracer(tmp_path / "t.jsonl", run_id="r", model="m")
    tools = ToolRegistry([Tool("noop", "No-op.", {"type": "object", "properties": {}}, lambda: "ok")])
    agent = Agent(AgentSpec("architecte", "sys", "v1", tools, Answer.model_json_schema()), client, tracer, LoopConfig())
    return agent, client


def test_schema_retry_is_constrained_and_tool_free(tmp_path):
    agent, client = _tool_setup(tmp_path, ['{"components": 3}', '{"count": 3}'])  # wrong key, as observed
    run_stage(agent, "go", Answer, max_retries=2)
    assert client.requests[0]["tools"] is not None and client.requests[0]["format"] is None
    assert client.requests[1]["tools"] is None and client.requests[1]["format"] == Answer.model_json_schema()


def test_check_retry_keeps_tools(tmp_path):
    agent, client = _tool_setup(tmp_path, ['{"count": 1}', '{"count": 2}'])
    run_stage(agent, "go", Answer, max_retries=2, check=lambda a: None if a.count > 1 else "too low")
    assert client.requests[1]["tools"] is not None
