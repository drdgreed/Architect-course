"""Round 2 regression tests for M2.1 (R2-lessons-m2-m3a-08)."""
import pytest

from fakes import FakeClient

pe = pytest.importorskip("plan_execute", reason="plan_execute.py not found in LAB_DIR")


def test_a_plan_with_a_tool_step_and_no_approver_is_refused_not_run():
    ran = []
    plan = [{"step": 1, "description": "d", "tool": "t", "args": {}}]
    with pytest.raises(ValueError):
        pe.execute_plan(None, plan, {"t": lambda: ran.append(1) or "ran"}, model="m")
    assert ran == []


def test_a_plan_with_no_tool_step_does_not_need_an_approver():
    from fakes import reply, text
    out = pe.execute_plan(FakeClient([reply(text("done"))]),
                          [{"step": 1, "description": "just think", "tool": None, "args": {}}], {}, model="m")
    assert out["status"] == "ok"




