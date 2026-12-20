from eval.matching import lexical_embed
from eval.variance import pairwise_overlap, run_trials, stats, summarise_trials
from tests.test_metrics import _summary


def _req(id, statement):
    return {"id": id, "statement": statement, "priority": "must", "source_section": "3.2",
            "anchor": "Each extracted field must carry a confidence score"}


A = _summary([_req("FR-01", "Attach a confidence score to every extracted field."),
              _req("FR-02", "Route low-confidence fields to a human reviewer.")])
B = _summary([_req("FR-01", "Attach a confidence score to every extracted field."),
              _req("FR-02", "Support single sign-on through Entra ID for all users.")])


def test_stats():
    assert stats([0.5, 0.7]) == {"mean": 0.6, "std": 0.1, "min": 0.5, "max": 0.7}
    assert stats([]) is None


def test_overlap_identical_and_partial():
    assert pairwise_overlap([A, A], lexical_embed, 0.8)["overlap"]["mean"] == 1.0
    assert pairwise_overlap([A, B], lexical_embed, 0.8)["overlap"]["mean"] == round(1 / 3, 3)  # 1 shared of 3


def test_failed_runs_count_against_schema_validity():
    outcomes = iter([A, RuntimeError("bad json"), B])

    def run_once():
        x = next(outcomes)
        if isinstance(x, Exception):
            raise x
        return x

    summaries, errors = run_trials(3, run_once)
    assert len(summaries) == 2 and errors == ["RuntimeError: bad json"]
    scores = [{"recall": 0.5, "precision_grounded": 1.0, "precision_vs_ground_truth": 0.5, "judge_mean": None,
               "extracted": 2}] * 2
    out = summarise_trials("full", scores, errors, summaries, lexical_embed, 0.8)
    assert out["runs"] == 3 and out["schema_valid_rate"] == 0.667
    assert out["metrics"]["recall"]["std"] == 0.0 and out["metrics"]["judge_mean"] is None
    assert out["requirement_overlap"]["pairs"] == 1
