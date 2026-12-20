import json

import pytest

from rfp_agent.tools import MAX_RESULT_CHARS, Tool, ToolRegistry


def _echo_tool():
    return Tool(
        name="echo",
        description="Echo a word n times.",
        parameters={
            "type": "object",
            "properties": {"word": {"type": "string"}, "n": {"type": "integer"}, "mode": {"type": "string", "enum": ["a", "b"]}},
            "required": ["word"],
        },
        func=lambda word, n=1, mode="a": {"echo": [word] * n},
    )


def test_declaration_shape():
    decl = ToolRegistry([_echo_tool()]).declarations()[0]
    assert decl["type"] == "function"
    assert decl["function"]["name"] == "echo"
    assert decl["function"]["parameters"]["required"] == ["word"]


def test_dispatch_calls_function_and_serialises_result():
    r = ToolRegistry([_echo_tool()]).dispatch("echo", {"word": "hi", "n": 2})
    assert r.ok and json.loads(r.content) == {"echo": ["hi", "hi"]}


def test_arguments_given_as_json_string_are_accepted():
    r = ToolRegistry([_echo_tool()]).dispatch("echo", '{"word": "hi"}')
    assert r.ok


@pytest.mark.parametrize(
    "name,args,fragment",
    [
        ("nope", {}, "Unknown tool"),
        ("echo", {}, "missing required argument 'word'"),
        ("echo", {"word": "x", "extra": 1}, "unknown argument 'extra'"),
        ("echo", {"word": "x", "n": "2"}, "must be integer"),
        ("echo", {"word": "x", "n": True}, "must be integer"),
        ("echo", {"word": "x", "mode": "c"}, "must be one of"),
        ("echo", "{not json", "not valid JSON"),
    ],
)
def test_failures_come_back_as_error_results_not_exceptions(name, args, fragment):
    r = ToolRegistry([_echo_tool()]).dispatch(name, args)
    assert not r.ok and fragment in r.error
    assert json.loads(r.content)["error"] == r.error  # the model sees the same message


def test_exception_inside_tool_is_reported():
    boom = Tool("boom", "Fails.", {"type": "object", "properties": {}}, lambda: 1 / 0)
    r = ToolRegistry([boom]).dispatch("boom", {})
    assert not r.ok and "ZeroDivisionError" in r.error


def test_long_results_are_truncated():
    big = Tool("big", "Big.", {"type": "object", "properties": {}}, lambda: "x" * (MAX_RESULT_CHARS + 10))
    r = ToolRegistry([big]).dispatch("big", {})
    assert r.ok and "truncated" in r.content and len(r.content) < MAX_RESULT_CHARS + 100


def test_subset_and_duplicate_registration():
    reg = ToolRegistry([_echo_tool()])
    assert reg.subset(["echo"]).names() == ["echo"]
    with pytest.raises(KeyError):
        reg.subset(["missing"])
    with pytest.raises(ValueError):
        reg.register(_echo_tool())
