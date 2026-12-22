"""Metrics dashboard (stretch goal): reads the files the eval and the pipeline already write.

    pip install streamlit==1.69.0
    streamlit run dashboard.py

Nothing here calls a model. Page 1 reads eval/results/<timestamp>/results.json; page 2 reads any
trace.jsonl through the same aggregation as `rfp-agent trace`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from eval.trace_stats import aggregate
from rfp_agent.trace import read_trace

st.set_page_config(page_title="RFP agent metrics", layout="wide")
st.title("RFP agent metrics")

def mean(d: dict | None, *keys: str) -> float | None:
    """Follow keys into nested result dicts; failed configurations hold None instead of numbers."""
    for k in keys:
        d = (d or {}).get(k)
    return d


# Folders starting with "_" (e.g. _partial_<timestamp>) are leftovers from interrupted evals, not results.
results_dirs = sorted((p for p in Path("eval/results").glob("*/results.json") if not p.parent.name.startswith("_")),
                      reverse=True)
traces = [Path("outputs/sample/trace.jsonl"), *sorted(Path("outputs/runs").glob("*/trace.jsonl"), reverse=True)]
traces = [t for t in traces if t.exists()]

quality, observability = st.tabs(["Evaluation", "Trace"])

with quality:
    if not results_dirs:
        st.info("No eval results yet. Run `rfp-agent eval` first.")
    else:
        path = st.selectbox("Eval result", results_dirs, format_func=lambda p: p.parent.name)
        r = json.loads(path.read_text())
        st.caption(f"generator {r['generator']} · judge {r['judge']} · {r['runs_per_config']} run(s) per configuration")

        rows = []
        for name, c in r["configs"].items():
            m = c["summary"].get("metrics")
            rows.append({
                "config": name,
                "valid runs": c["summary"]["schema_valid_rate"],
                "recall": mean(m, "recall", "mean"),
                "precision (grounded)": mean(m, "precision_grounded", "mean"),
                "precision (vs GT)": mean(m, "precision_vs_ground_truth", "mean"),
                "judge (1-5)": mean(m, "judge_mean", "mean"),
                "run overlap": mean(c["summary"], "requirement_overlap", "overlap", "mean"),
                "tokens/run": (c["observability"]["totals"]["input_tokens"]
                               + c["observability"]["totals"]["output_tokens"]) // max(c["summary"]["runs"], 1),
            })
        table = pd.DataFrame(rows).set_index("config")
        shares = ["valid runs", "recall", "precision (grounded)", "precision (vs GT)", "run overlap"]
        st.subheader("Quality by configuration (mean across runs)")
        st.dataframe(table, width="stretch",
                     column_config={c: st.column_config.NumberColumn(format="percent") for c in shares})
        st.bar_chart(table[shares[:4]].fillna(0), stack=False, y_label="share")

        name = st.selectbox("Configuration", list(r["configs"]))
        c = r["configs"][name]
        if c["per_run"]:
            st.subheader("Per run")
            st.dataframe(pd.DataFrame(c["per_run"])[
                ["run_id", "extracted", "matched", "recall", "precision_grounded", "precision_vs_ground_truth"]],
                width="stretch")
            st.subheader("Ground-truth items missed most often")
            st.dataframe(pd.DataFrame(c["missed_most_often"], columns=["item", "times missed"]), hide_index=True)
        else:
            st.warning("No valid runs: " + "; ".join((c["summary"].get("errors") or [])[:1]))

with observability:
    if not traces:
        st.info("No trace files yet. Run `rfp-agent run` first.")
    else:
        path = st.selectbox("Trace", traces, format_func=str)
        rows = read_trace(path)
        stats = aggregate(rows)
        t = stats["totals"]
        cols = st.columns(5)
        cols[0].metric("LLM calls", t["llm_calls"])
        cols[1].metric("Tool calls", t["tool_calls"])
        cols[2].metric("Tokens", f"{t['input_tokens'] + t['output_tokens']:,}")
        cols[3].metric("Cost", f"${t['cost_usd']:.4f}")
        wall = t["wall_time_s_per_run"]
        cols[4].metric("Wall time", f"{wall / 60:.1f} min" if wall else "n/a")

        agents = pd.DataFrame(stats["agents"]).T
        for col in ("p50_ms", "p95_ms", "max_ms"):
            agents[col.replace("_ms", " s")] = (agents.pop(col) / 1000).round(1)
        st.subheader("Per agent")
        st.dataframe(agents, width="stretch")
        left, right = st.columns(2)
        left.caption("Tokens in and out")
        left.bar_chart(agents[["input_tokens", "output_tokens"]], stack=False)
        right.caption("LLM call latency p50 and p95 (s)")
        right.bar_chart(agents[["p50 s", "p95 s"]], stack=False)

        if stats["events"]:
            st.subheader("Control-flow events")
            st.bar_chart(pd.Series(stats["events"], name="count"))

        st.subheader("Timeline")
        timeline = pd.DataFrame([{
            "time": row["ts"][11:19], "agent": row.get("agent"), "type": row["type"],
            "what": row.get("event") or row.get("tool") or ", ".join(row.get("tools_requested", [])),
            "tokens": (row.get("input_tokens") or 0) + (row.get("output_tokens") or 0) or None,
            "latency s": round(row["latency_ms"] / 1000, 1) if row.get("latency_ms") else None,
        } for row in rows])
        st.dataframe(timeline, width="stretch", hide_index=True)
