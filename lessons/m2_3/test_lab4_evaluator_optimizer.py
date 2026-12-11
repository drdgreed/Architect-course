"""Lab 4 acceptance tests: evaluator-optimizer with a rubric (offline)."""
import json

import pytest

from fakes_m23 import ScriptClient, prompt_of

p = pytest.importorskip("patterns", reason="patterns.py not found in LAB_DIR")
CRIT = ["accuracy", "tone"]


def ev(a, t, fb="tighten it"):
    return json.dumps({"scores": {"accuracy": a, "tone": t}, "feedback": fb})


def test_stops_immediately_when_the_first_draft_clears_the_threshold():
    c = ScriptClient(["draft1", ev(5, 4)])
    out = p.evaluator_optimizer(c, "task", CRIT, model="m")
    assert out["stop"] == "threshold" and out["history"] == [4.5] and len(c.calls) == 2


def test_score_improves_across_two_rounds_and_feedback_is_used():
    c = ScriptClient(["d1", ev(2, 2, "cite the refund window"), "d2", ev(3, 4, "softer opening"), "d3", ev(5, 5)])
    out = p.evaluator_optimizer(c, "task", CRIT, model="m", max_rounds=2)
    assert out["history"] == [2.0, 3.5, 5.0] and out["draft"] == "d3" and out["stop"] == "threshold"
    assert "cite the refund window" in prompt_of(c.calls[2]) and "d1" in prompt_of(c.calls[2])


def test_evaluator_gets_the_rubric_and_its_own_model():
    c = ScriptClient(["d1", ev(5, 5)])
    p.evaluator_optimizer(c, "task", CRIT, model="gen", evaluator_model="judge")
    assert c.calls[0]["model"] == "gen" and c.calls[1]["model"] == "judge"
    sys = str(c.calls[1]["system"])
    assert "accuracy" in sys and "tone" in sys


def test_round_cap_and_best_draft():
    c = ScriptClient(["d1", ev(4, 3), "d2", ev(2, 2), "d3", ev(3, 3)])
    out = p.evaluator_optimizer(c, "task", CRIT, model="m", threshold=5, max_rounds=2)
    assert out["stop"] == "max_rounds" and out["draft"] == "d1" and len(out["history"]) == 3


@pytest.mark.parametrize("bad", ["great work!", json.dumps({"scores": {"accuracy": 5}, "feedback": ""}), "{}"])
def test_bad_evaluator_output_stops_safely_with_the_best_draft(bad):
    out = p.evaluator_optimizer(ScriptClient(["d1", bad]), "task", CRIT, model="m")
    assert out["stop"] == "evaluator_error" and out["draft"] == "d1"
