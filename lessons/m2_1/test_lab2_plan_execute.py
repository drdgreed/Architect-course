"""Lab 2 acceptance tests: plan-then-execute with an approval gate (offline)."""
import json

import pytest

from fakes import FakeClient, reply, text

pe = pytest.importorskip("plan_execute", reason="plan_execute.py not found in LAB_DIR")

PLAN = [
    {"step": 1, "description": "Find the refund policy", "tool": "search", "args": {"query": "refund"}},
    {"step": 2, "description": "Compute 30 * 2", "tool": "calc", "args": {"expression": "30*2"}},
    {"step": 3, "description": "Write the answer", "tool": None, "args": {}},
]


def planner_client(obj_or_text):
    t = obj_or_text if isinstance(obj_or_text, str) else json.dumps(obj_or_text)
    return FakeClient([reply(text(t))])


def test_valid_plan_is_returned_as_a_list_of_steps():
    plan = pe.make_plan(planner_client(PLAN), "goal", ["search", "calc"], model="m")
    assert [s["step"] for s in plan] == [1, 2, 3]


def test_json_in_a_code_fence_is_accepted():
    plan = pe.make_plan(planner_client("```json\n" + json.dumps(PLAN) + "\n```"), "g", ["search", "calc"], model="m")
    assert len(plan) == 3


def test_planner_prose_is_rejected():
    with pytest.raises(pe.PlanError):
        pe.make_plan(planner_client("First I will search."), "g", ["search"], model="m")


def test_unknown_tool_in_plan_is_rejected_before_anything_runs():
    bad = [{"step": 1, "description": "x", "tool": "rm_rf", "args": {}}]
    with pytest.raises(pe.PlanError):
        pe.make_plan(planner_client(bad), "g", ["search"], model="m")


def test_oversized_plan_is_rejected():
    big = [{"step": i, "description": "x", "tool": None, "args": {}} for i in range(1, 30)]
    with pytest.raises(pe.PlanError):
        pe.make_plan(planner_client(big), "g", [], model="m")


def test_execution_runs_tools_in_order_and_synthesizes_last():
    calls = []
    fns = {"search": lambda query: calls.append(("search", query)) or "30 days",
           "calc": lambda expression: calls.append(("calc", expression)) or "60"}
    client = FakeClient([reply(text("Refunds are allowed for 30 days (60 total)."))])
    out = pe.execute_plan(client, PLAN, fns, model="m", approve=lambda plan: True)
    assert [c[0] for c in calls] == ["search", "calc"]
    assert out["status"] == "ok" and "30 days" in out["final"]
    assert "30 days" in client.calls[0]["messages"][0]["content"]  # prior results are fed forward


def test_rejected_plan_runs_nothing_and_makes_no_model_call():
    ran = []
    client = FakeClient([])
    out = pe.execute_plan(client, PLAN, {"search": lambda **k: ran.append(1), "calc": lambda **k: ran.append(1)},
                          model="m", approve=lambda plan: False)
    assert out["status"] == "rejected" and not ran and not client.calls


def test_approval_callback_sees_the_whole_plan():
    seen = []
    pe.execute_plan(FakeClient([reply(text("ok"))]), PLAN,
                    {"search": lambda **k: "a", "calc": lambda **k: "b"}, model="m",
                    approve=lambda plan: seen.append(plan) or True)
    assert seen == [PLAN]


def test_tool_failure_halts_execution_and_names_the_step():
    def boom(**k):
        raise RuntimeError("search is down")
    client = FakeClient([])
    out = pe.execute_plan(client, PLAN, {"search": boom, "calc": lambda **k: "60"}, model="m",
                          approve=lambda plan: True)
    assert out["status"] == "step_failed" and out["failed_step"] == 1
    assert not client.calls
