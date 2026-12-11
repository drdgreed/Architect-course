"""Lab 3 acceptance tests: reflection with an external critic and a stop rule (offline)."""
import json

import pytest

from fakes import FakeClient, reply, text

ref = pytest.importorskip("reflection", reason="reflection.py not found in LAB_DIR")


def crit(score, fb="fix it"):
    return reply(text(json.dumps({"score": score, "feedback": fb})))


def test_good_first_draft_costs_two_calls():
    c = FakeClient([reply(text("draft1")), crit(5)])
    out = ref.reflect_and_improve(c, "task", model="m")
    assert out["draft"] == "draft1" and out["stop"] == "threshold"
    assert out["rounds"] == 0 and out["model_calls"] == 2


def test_feedback_reaches_the_revision_request():
    c = FakeClient([reply(text("d1")), crit(2, "add the refund window"), reply(text("d2")), crit(5)])
    out = ref.reflect_and_improve(c, "task", model="m")
    assert out["draft"] == "d2" and out["rounds"] == 1 and out["scores"] == [2, 5]
    revision_request = json.dumps(c.calls[2]["messages"])
    assert "add the refund window" in revision_request and "d1" in revision_request


def test_critic_is_a_separate_call_with_its_own_instructions():
    c = FakeClient([reply(text("d1")), crit(5)])
    ref.reflect_and_improve(c, "task", model="actor", critic_model="critic")
    assert c.calls[0]["model"] == "actor" and c.calls[1]["model"] == "critic"
    assert c.calls[1].get("system") and c.calls[1]["system"] != c.calls[0].get("system")


def test_max_rounds_bounds_the_loop():
    script = [reply(text("d0")), crit(1)] + [x for i in range(1, 10) for x in (reply(text(f"d{i}")), crit(1))]
    c = FakeClient(script)
    out = ref.reflect_and_improve(c, "task", model="m", max_rounds=2)
    assert out["stop"] == "max_rounds" and out["rounds"] == 2 and len(c.calls) == 2 + 2 * 2


def test_returns_the_best_draft_not_the_last_one():
    c = FakeClient([reply(text("good")), crit(3), reply(text("worse")), crit(1), reply(text("bad")), crit(2)])
    out = ref.reflect_and_improve(c, "task", model="m", threshold=5, max_rounds=2)
    assert out["draft"] == "good"


def test_unparseable_critic_output_stops_safely():
    c = FakeClient([reply(text("d1")), reply(text("Looks fine to me!"))])
    out = ref.reflect_and_improve(c, "task", model="m")
    assert out["stop"] == "critic_error" and out["draft"] == "d1"
