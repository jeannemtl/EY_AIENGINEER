import json

import pytest

from eval.judge import DIMENSIONS, agreement, calibrate, judge_summary
from rfp_agent.llm import LLMResponse, ScriptedClient
from tests.test_metrics import _summary


def _scores(**override):
    base = {d: {"score": 4, "justification": "Reasonable."} for d in DIMENSIONS}
    for k, v in override.items():
        base[k] = {"score": v, "justification": "Adjusted."}
    return LLMResponse(content=json.dumps(base), input_tokens=900, output_tokens=120)


SUMMARY = _summary([{"id": "FR-01", "statement": "Each extracted field must carry a confidence score.",
                     "priority": "must", "source_section": "3.2",
                     "anchor": "Each extracted field must carry a confidence score"}])


def test_judge_summary_sends_rfp_and_summary_with_schema():
    client = ScriptedClient([_scores(clarity=2)], model="llama3.1:8b")
    out = judge_summary(client, SUMMARY)
    assert out["scores"]["clarity"] == 2 and out["mean"] == 3.6 and out["judge_model"] == "llama3.1:8b"
    req = client.requests[0]
    assert "Score each dimension" in req["messages"][0]["content"]
    assert "Harbourline" in req["messages"][1]["content"] and "FR-01" in req["messages"][1]["content"]
    assert req["format"]["required"] == list(DIMENSIONS)


def test_agreement_metrics():
    hand = [dict.fromkeys(DIMENSIONS, 4), dict.fromkeys(DIMENSIONS, 2)]
    judge = [dict.fromkeys(DIMENSIONS, 4), dict.fromkeys(DIMENSIONS, 4)]
    a = agreement(hand, judge)["grounding"]
    assert a == {"exact": 0.5, "within_1": 0.5, "mae": 1.0}


def test_calibrate_end_to_end(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "summary.json").write_text(SUMMARY.model_dump_json())
    hand = tmp_path / "hand.json"
    hand.write_text(json.dumps({"entries": [{"summary": str(run), "scores": dict.fromkeys(DIMENSIONS, 4)}]}))
    out = calibrate(ScriptedClient([_scores(grounding=3)]), hand)
    assert out["n"] == 1 and out["agreement"]["grounding"]["within_1"] == 1.0
    assert out["agreement"]["clarity"]["exact"] == 1.0


def test_calibrate_needs_hand_scores():
    with pytest.raises(ValueError, match="score a few summaries by hand"):
        calibrate(ScriptedClient([]))
