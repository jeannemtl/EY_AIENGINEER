"""LLM client: sends messages and tool declarations to the model, returns a normalised response.

Supports plan step 4 (the agent loop needs a model to talk to). The loop depends only
on the small LLMClient protocol, so the backend can change without touching the loop:
- OllamaClient talks to a local Ollama server over its HTTP API (/api/chat, /api/embed),
  using only the standard library.
- ScriptedClient replays canned responses. It exists for unit tests and for exercising
  the pipeline offline; its outputs are never reported as model results.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol

from rfp_agent.config import ModelConfig


class LLMError(RuntimeError):
    """The model backend could not produce a response (connection, HTTP or protocol error)."""


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any] | str  # the registry accepts either; some models send a JSON string


@dataclass(frozen=True)
class LLMResponse:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    done_reason: str = ""
    model: str = ""

    def as_message(self) -> dict[str, Any]:
        """The assistant message to append to the conversation history."""
        msg: dict[str, Any] = {"role": "assistant", "content": self.content}
        if self.tool_calls:
            msg["tool_calls"] = [{"function": {"name": c.name, "arguments": c.arguments}} for c in self.tool_calls]
        return msg


class LLMClient(Protocol):
    model: str

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        format: dict[str, Any] | str | None = None,
    ) -> LLMResponse: ...


class OllamaClient:
    """Minimal Ollama /api/chat client (non-streaming)."""

    # Connection resets and 5xx only; model mistakes are handled by the loop. The waits are
    # long enough for a transient server wedge to clear (observed: Ollama intermittently
    # returning 500 "failed to load model vocabulary required for format").
    BACKOFF_S: tuple[float, ...] = (2.0, 5.0, 10.0)

    def __init__(self, cfg: ModelConfig, model: str | None = None, temperature: float | None = None):
        self.cfg = cfg
        self.model = model or cfg.name
        self.temperature = cfg.temperature if temperature is None else temperature
        self._send_think = True  # dropped if the server says this model has no thinking switch

    # -- HTTP --------------------------------------------------------------------
    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = self.cfg.base_url.rstrip("/") + path
        data = json.dumps(payload).encode("utf-8")
        last_err: Exception | None = None
        waits = list(self.BACKOFF_S) + [None]
        for wait in waits:
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=self.cfg.timeout_s) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")
                if e.code < 500:
                    raise LLMError(f"Ollama {path} returned HTTP {e.code}: {body}") from e
                last_err = LLMError(f"Ollama {path} returned HTTP {e.code}: {body}")
            except TimeoutError as e:  # a slow generation repeats if retried: fail now
                raise LLMError(f"Ollama {path} timed out after {self.cfg.timeout_s} s: {e}") from e
            except (urllib.error.URLError, ConnectionError) as e:
                if isinstance(getattr(e, "reason", None), TimeoutError):
                    raise LLMError(f"Ollama {path} timed out after {self.cfg.timeout_s} s") from e
                last_err = LLMError(f"Cannot reach Ollama at {url}: {e}. Is `ollama serve` running?")
            if wait is not None:
                time.sleep(wait)
        raise last_err  # type: ignore[misc]

    # -- chat --------------------------------------------------------------------
    def chat(self, messages, tools=None, format=None) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": self.temperature, "seed": self.cfg.seed, "num_ctx": self.cfg.num_ctx,
                        "num_predict": self.cfg.max_output_tokens},
        }
        if tools:
            payload["tools"] = tools
        if format is not None:
            payload["format"] = format  # "json" or a JSON schema: constrained decoding
        if self._send_think:
            payload["think"] = self.cfg.think

        t0 = time.perf_counter()
        try:
            data = self._post("/api/chat", payload)
        except LLMError as e:
            if self._send_think and "think" in str(e).lower():
                self._send_think = False  # model without a thinking switch: retry once without it
                payload.pop("think", None)
                data = self._post("/api/chat", payload)
            else:
                raise
        latency_ms = (time.perf_counter() - t0) * 1000
        return self._parse(data, latency_ms)

    def _parse(self, data: dict[str, Any], latency_ms: float) -> LLMResponse:
        if "message" not in data:
            raise LLMError(f"Unexpected Ollama response: {str(data)[:300]}")
        msg = data["message"]
        calls = [
            ToolCall(name=c["function"]["name"], arguments=c["function"].get("arguments", {}))
            for c in msg.get("tool_calls") or []
        ]
        return LLMResponse(
            content=msg.get("content", "") or "",
            tool_calls=calls,
            input_tokens=int(data.get("prompt_eval_count", 0) or 0),
            output_tokens=int(data.get("eval_count", 0) or 0),
            latency_ms=latency_ms,
            done_reason=data.get("done_reason", ""),
            model=data.get("model", self.model),
        )

    # -- embeddings (used by the eval matcher, step 20) --------------------------
    def embed(self, texts: list[str], model: str) -> list[list[float]]:
        data = self._post("/api/embed", {"model": model, "input": texts})
        return data["embeddings"]


class ScriptedClient:
    """Replays a fixed list of responses and records every request. For tests and offline dry runs only."""

    def __init__(self, responses: list[LLMResponse], model: str = "scripted"):
        self.model = model
        self._responses = list(responses)
        self.requests: list[dict[str, Any]] = []

    def chat(self, messages, tools=None, format=None) -> LLMResponse:
        self.requests.append({"messages": [dict(m) for m in messages], "tools": tools, "format": format})
        if not self._responses:
            raise LLMError("ScriptedClient ran out of responses")
        return self._responses.pop(0)


def make_client(cfg: ModelConfig) -> LLMClient:
    if cfg.provider == "ollama":
        return OllamaClient(cfg)
    raise ValueError(f"Unsupported provider {cfg.provider!r}")
