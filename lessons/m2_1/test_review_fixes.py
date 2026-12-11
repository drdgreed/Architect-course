"""Regression tests for the code-review findings on M2.1 (R-M2M3A-01, R-M2M3A-02).

Each test fails on the pre-fix reference and passes on the fixed one.
"""
import json

import pytest

from fakes import FakeClient, reply, text, tool_use

agent_loop = pytest.importorskip("agent_loop", reason="agent_loop.py not found in LAB_DIR")
pe = pytest.importorskip("plan_execute", reason="plan_execute.py not found in LAB_DIR")
ref = pytest.importorskip("reflection", reason="reflection.py not found in LAB_DIR")

DEFS = [{"name": "f", "description": "x", "input_schema": {"type": "object"}},
        {"name": "g", "description": "x", "input_schema": {"type": "object"}}]


def f(x):
    raise KeyError("nope")


def g():
    return "ok"


def run(script, **kw):
    client = FakeClient(script)
    return agent_loop.run_agent(client, "go", {"f": f, "g": g}, DEFS, model="m", **kw)


def test_a_success_between_two_identical_failures_does_not_reset_the_counter():
    script = [reply(tool_use("a", "f", x=1), tool_use("b", "g")),
              reply(tool_use("c", "f", x=1), tool_use("d", "g")),
              reply(text("never reached"))]
    res = run(script)
    assert res.stop == "repeat_failure"


def test_repeat_failure_still_answers_every_tool_use_block_of_the_turn():
    script = [reply(tool_use("a", "f", x=1), tool_use("b", "f", x=1), tool_use("c", "g"))]
    res = run(script)
    assert res.stop == "repeat_failure"
    ids = [r["tool_use_id"] for r in res.messages[-1]["content"]]
    assert ids == ["a", "b", "c"]


def test_list_and_dict_inputs_are_keyed_without_error():
    script = [reply(tool_use("a", "f", x=[1, {"k": 2}])), reply(tool_use("b", "f", x=[1, {"k": 2}]))]
    assert run(script).stop == "repeat_failure"


def test_plan_step_that_is_not_an_object_is_a_plan_error():
    plan = ["a"]
    with pytest.raises(pe.PlanError):
        pe.make_plan(FakeClient([reply(text(json.dumps(plan)))]), "g", ["search"], model="m")


def test_tool_missing_from_tool_fns_is_reported_as_a_failed_step():
    plan = [{"step": 1, "description": "d", "tool": "search", "args": {}}]
    out = pe.execute_plan(FakeClient([]), plan, {}, model="m", approve=lambda p: True)
    assert out["status"] == "step_failed" and out["failed_step"] == 1


@pytest.mark.parametrize("score", [99, 0, -3, float("nan"), True, "5"])
def test_out_of_range_or_non_numeric_critic_score_is_a_critic_error(score):
    raw = '{"score": %s, "feedback": "x"}' % ("NaN" if score != score else json.dumps(score))
    c = FakeClient([reply(text("d1")), reply(text(raw))])
    out = ref.reflect_and_improve(c, "task", model="m")
    assert out["stop"] == "critic_error" and out["scores"] == []
