"""Step 22: turn trace files into token, latency and cost tables per agent and per tool.

Works on one run's trace or many (rows are pooled), so the same tables serve a single
run in the demo and the repeated runs of the harness.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from rfp_agent.trace import read_trace


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile; p in 0-100."""
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


def _latency(values: list[float]) -> dict[str, float]:
    return {"p50_ms": round(percentile(values, 50), 1), "p95_ms": round(percentile(values, 95), 1),
            "max_ms": round(max(values, default=0.0), 1)}


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    agents: dict[str, dict[str, Any]] = defaultdict(lambda: {"llm_calls": 0, "input_tokens": 0, "output_tokens": 0,
                                                             "cost_usd": 0.0, "_lat": []})
    tools: dict[str, dict[str, Any]] = defaultdict(lambda: {"calls": 0, "failures": 0, "_lat": []})
    events: Counter[str] = Counter()
    starts, ends = {}, {}

    for r in rows:
        if r["type"] == "llm_call":
            a = agents[r["agent"]]
            a["llm_calls"] += 1
            a["input_tokens"] += r["input_tokens"]
            a["output_tokens"] += r["output_tokens"]
            a["cost_usd"] += r["cost_usd"]
            a["_lat"].append(r["latency_ms"])
        elif r["type"] == "tool_call":
            t = tools[r["tool"]]
            t["calls"] += 1
            t["failures"] += 0 if r["ok"] else 1
            t["_lat"].append(r["latency_ms"])
        elif r["type"] == "event":
            events[r["event"]] += 1
            if r["event"] == "run_start":
                starts[r["run_id"]] = r["ts"]
            elif r["event"] in ("run_end", "run_failed"):
                ends[r["run_id"]] = r["ts"]

    def finish(d: dict[str, Any]) -> dict[str, Any]:
        out = {k: v for k, v in d.items() if k != "_lat"} | _latency(d["_lat"])
        if "cost_usd" in out:
            out["cost_usd"] = round(out["cost_usd"], 6)
        return out

    agent_rows = {name: finish(d) for name, d in agents.items()}
    wall = [(datetime.fromisoformat(ends[i]) - datetime.fromisoformat(s)).total_seconds()
            for i, s in starts.items() if i in ends]
    all_llm = [lat for d in agents.values() for lat in d["_lat"]]
    return {
        "runs": len(starts),
        "agents": agent_rows,
        "tools": {name: finish(d) for name, d in tools.items()},
        "events": dict(events),
        "totals": {
            "llm_calls": sum(a["llm_calls"] for a in agent_rows.values()),
            "input_tokens": sum(a["input_tokens"] for a in agent_rows.values()),
            "output_tokens": sum(a["output_tokens"] for a in agent_rows.values()),
            "cost_usd": round(sum(a["cost_usd"] for a in agent_rows.values()), 6),
            "tool_calls": sum(t["calls"] for t in tools.values()),
            "llm_latency": _latency(all_llm),
            "wall_time_s_per_run": round(sum(wall) / len(wall), 1) if wall else None,
        },
    }


def aggregate_paths(paths: list[str | Path]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for p in paths:
        p = Path(p)
        rows += read_trace(p / "trace.jsonl" if p.is_dir() else p)
    return aggregate(rows)


def to_markdown(stats: dict[str, Any]) -> str:
    t = stats["totals"]
    lines = [f"Runs: {stats['runs']} · LLM calls: {t['llm_calls']} · tool calls: {t['tool_calls']} · "
             f"tokens in/out: {t['input_tokens']}/{t['output_tokens']} · cost: ${t['cost_usd']:.4f} · "
             f"wall time per run: {t['wall_time_s_per_run']} s\n",
             "| Agent | LLM calls | Tokens in | Tokens out | Cost (USD) | p50 ms | p95 ms |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {n} | {a['llm_calls']} | {a['input_tokens']} | {a['output_tokens']} | {a['cost_usd']:.4f} | "
              f"{a['p50_ms']} | {a['p95_ms']} |" for n, a in stats["agents"].items()]
    lines += ["", "| Tool | Calls | Failures | p50 ms | p95 ms |", "|---|---|---|---|---|"]
    lines += [f"| {n} | {x['calls']} | {x['failures']} | {x['p50_ms']} | {x['p95_ms']} |"
              for n, x in stats["tools"].items()]
    if stats["events"]:
        lines += ["", "| Event | Count |", "|---|---|"]
        lines += [f"| {e} | {c} |" for e, c in sorted(stats["events"].items())]
    return "\n".join(lines) + "\n"
