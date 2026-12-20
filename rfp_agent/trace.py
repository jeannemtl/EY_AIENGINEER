"""Step 3: the run trace (trace.jsonl).

Every LLM call and every tool call appends one timestamped JSON line recording the
agent, tokens, latency, cost and tools used, plus the run ID, model and prompt
version. Control-flow events (loop cutoffs, retries, revision rounds) are recorded
the same way so a run can be reconstructed from the trace alone.

Lines are flushed as they are written, so a crashed run still leaves a usable trace.

The trace holds what happened and the numbers, not prompt or response text. With
debug mode on (debug_path set), each LLM call's full request messages and response
also go to a separate messages.jsonl, joined to the trace by call_id. This keeps the
main trace small and free of RFP content while still allowing a word-for-word replay
when diagnosing a failure.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def new_run_id() -> str:
    """Sortable, unique run ID, e.g. 20261220T193512Z-3f9a1c."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]


@dataclass(frozen=True)
class Pricing:
    """USD per million tokens. Local Ollama costs nothing per token, so the default is 0;
    set a shadow price to estimate what the same run would cost on a hosted model."""

    input_per_mtok: float = 0.0
    output_per_mtok: float = 0.0

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (input_tokens * self.input_per_mtok + output_tokens * self.output_per_mtok) / 1_000_000


class Tracer:
    def __init__(
        self,
        path: str | Path,
        run_id: str,
        model: str,
        pricing: Pricing | None = None,
        debug_path: str | Path | None = None,
    ):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id
        self.model = model
        self.pricing = pricing or Pricing()
        self._fh = self.path.open("a", encoding="utf-8")
        self.debug_path = Path(debug_path) if debug_path else None
        self._debug_fh = self.debug_path.open("a", encoding="utf-8") if self.debug_path else None

    @property
    def debug(self) -> bool:
        return self._debug_fh is not None

    # -- writing -----------------------------------------------------------------
    def _write(self, record: dict[str, Any]) -> dict[str, Any]:
        line = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "run_id": self.run_id,
            **record,
        }
        self._fh.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
        self._fh.flush()
        return line

    def llm_call(
        self,
        *,
        agent: str,
        prompt_version: str,
        input_tokens: int,
        output_tokens: int,
        latency_ms: float,
        tools_requested: list[str],
        iteration: int,
        model: str | None = None,
        messages: list[dict[str, Any]] | None = None,
        response: Any = None,
    ) -> dict[str, Any]:
        """Record one LLM call. `messages` and `response` are only stored in debug mode."""
        call_id = uuid.uuid4().hex[:12]
        if self._debug_fh is not None:
            self._debug_fh.write(
                json.dumps(
                    {"call_id": call_id, "run_id": self.run_id, "agent": agent, "iteration": iteration,
                     "messages": messages, "response": response},
                    ensure_ascii=False,
                    default=str,
                )
                + "\n"
            )
            self._debug_fh.flush()
        return self._write(
            {
                "type": "llm_call",
                "call_id": call_id,
                "agent": agent,
                "model": model or self.model,
                "prompt_version": prompt_version,
                "iteration": iteration,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "latency_ms": round(latency_ms, 1),
                "cost_usd": round(self.pricing.cost(input_tokens, output_tokens), 6),
                "tools_requested": tools_requested,
            }
        )

    def tool_call(
        self, *, agent: str, tool: str, arguments: dict[str, Any], latency_ms: float, ok: bool, error: str | None = None
    ) -> dict[str, Any]:
        return self._write(
            {
                "type": "tool_call",
                "agent": agent,
                "tool": tool,
                "arguments": arguments,
                "latency_ms": round(latency_ms, 1),
                "ok": ok,
                "error": error,
            }
        )

    def event(self, *, agent: str, event: str, **data: Any) -> dict[str, Any]:
        """Control-flow events: run_start, loop_cutoff, validation_retry, revision_round, run_end..."""
        return self._write({"type": "event", "agent": agent, "event": event, **data})

    # -- lifecycle ---------------------------------------------------------------
    def close(self) -> None:
        for fh in (self._fh, self._debug_fh):
            if fh is not None and not fh.closed:
                fh.close()

    def __enter__(self) -> "Tracer":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class Stopwatch:
    """`with Stopwatch() as sw: ...` then sw.ms gives elapsed milliseconds."""

    def __enter__(self) -> "Stopwatch":
        self._t0 = time.perf_counter()
        self.ms = 0.0
        return self

    def __exit__(self, *exc: object) -> None:
        self.ms = (time.perf_counter() - self._t0) * 1000


def read_trace(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]
