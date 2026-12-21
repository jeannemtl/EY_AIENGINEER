import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from rfp_agent.config import ModelConfig
from rfp_agent.llm import LLMError, LLMResponse, OllamaClient, ScriptedClient, ToolCall


class _FakeOllama(BaseHTTPRequestHandler):
    requests: list = []
    reply: dict = {}
    status: int = 200
    reject_think: bool = False

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).requests.append(body)
        if type(self).reject_think and "think" in body:
            self._send(400, {"error": "model does not support think"})
            return
        self._send(type(self).status, type(self).reply)

    def _send(self, code, obj):
        raw = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    _FakeOllama.requests, _FakeOllama.status, _FakeOllama.reject_think = [], 200, False
    srv = HTTPServer(("127.0.0.1", 0), _FakeOllama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()


def _client(srv, **kw):
    return OllamaClient(ModelConfig(base_url=f"http://127.0.0.1:{srv.server_port}", timeout_s=5, **kw))


def test_chat_sends_options_tools_and_parses_tool_calls(server):
    _FakeOllama.reply = {
        "model": "qwen3:8b",
        "message": {"role": "assistant", "content": "", "tool_calls": [
            {"function": {"name": "lookup_section", "arguments": {"section_id": "4.2"}}}]},
        "prompt_eval_count": 812, "eval_count": 23, "done_reason": "stop",
    }
    tools = [{"type": "function", "function": {"name": "lookup_section", "parameters": {}}}]
    r = _client(server).chat([{"role": "user", "content": "hi"}], tools=tools, format={"type": "object"})
    sent = _FakeOllama.requests[0]
    assert sent["options"] == {"temperature": 0.0, "seed": 42, "num_ctx": 16384, "num_predict": 8192}
    assert sent["tools"] == tools and sent["format"] == {"type": "object"} and sent["stream"] is False
    assert sent["think"] is False
    assert r.tool_calls == [ToolCall("lookup_section", {"section_id": "4.2"})]
    assert (r.input_tokens, r.output_tokens, r.done_reason) == (812, 23, "stop")
    assert r.as_message()["tool_calls"][0]["function"]["name"] == "lookup_section"


def test_retries_without_think_when_model_has_no_switch(server):
    _FakeOllama.reject_think = True
    _FakeOllama.reply = {"message": {"role": "assistant", "content": "ok"}}
    c = _client(server)
    assert c.chat([{"role": "user", "content": "hi"}]).content == "ok"
    assert "think" in _FakeOllama.requests[0] and "think" not in _FakeOllama.requests[1]
    c.chat([{"role": "user", "content": "again"}])
    assert "think" not in _FakeOllama.requests[2]  # remembered for the rest of the run


def test_client_error_is_not_retried(server):
    _FakeOllama.status, _FakeOllama.reply = 404, {"error": "model not found"}
    with pytest.raises(LLMError, match="model not found"):
        _client(server).chat([{"role": "user", "content": "hi"}])
    assert len(_FakeOllama.requests) == 1


def test_unreachable_server_gives_actionable_error():
    c = OllamaClient(ModelConfig(base_url="http://127.0.0.1:9", timeout_s=1))
    c.BACKOFF_S = ()
    with pytest.raises(LLMError, match="ollama serve"):
        c.chat([{"role": "user", "content": "hi"}])


def test_scripted_client_replays_and_records():
    c = ScriptedClient([LLMResponse(content="a"), LLMResponse(content="b")])
    assert c.chat([{"role": "user", "content": "1"}]).content == "a"
    assert c.chat([{"role": "user", "content": "2"}]).content == "b"
    assert len(c.requests) == 2
    with pytest.raises(LLMError):
        c.chat([])


def test_server_error_is_retried_with_backoff_then_succeeds(server):
    calls = {"n": 0}
    original = _FakeOllama.do_POST

    def flaky(self):
        calls["n"] += 1
        if calls["n"] == 1:
            self.rfile.read(int(self.headers["Content-Length"]))
            self._send(500, {"error": "failed to load model vocabulary required for format"})
        else:
            original(self)

    _FakeOllama.do_POST = flaky
    try:
        _FakeOllama.reply = {"message": {"role": "assistant", "content": "ok"}}
        c = _client(server)
        c.BACKOFF_S = (0.0, 0.0, 0.0)
        assert c.chat([{"role": "user", "content": "hi"}], format={"type": "object"}).content == "ok"
        assert calls["n"] == 2
    finally:
        _FakeOllama.do_POST = original


def test_timeout_is_not_retried():
    import socket
    import time
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(8)  # accepts connections, never answers
    try:
        c = OllamaClient(ModelConfig(base_url=f"http://127.0.0.1:{sock.getsockname()[1]}", timeout_s=1))
        c.BACKOFF_S = (0.0, 0.0, 0.0)
        start = time.monotonic()
        with pytest.raises(LLMError, match="timed out"):
            c.chat([{"role": "user", "content": "hi"}])
        assert time.monotonic() - start < 2.5  # one attempt, not four
    finally:
        sock.close()
