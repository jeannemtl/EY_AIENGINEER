import json

import pytest

from eval.data import load_ground_truth


def test_bundled_ground_truth_loads_and_is_grounded():
    gt = load_ground_truth()
    assert len(gt.requirements) >= 40
    assert {r.category for r in gt.requirements} == {"functional", "technical", "implicit"}
    assert len(gt.ambiguities) >= 3


def test_ungrounded_ground_truth_is_rejected(tmp_path):
    doc = json.loads(open("eval/ground_truth.json").read())
    doc["requirements"][0]["anchor"] = "a sentence that is not in the RFP"
    f = tmp_path / "gt.json"
    f.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match=doc["requirements"][0]["id"]):
        load_ground_truth(f)
