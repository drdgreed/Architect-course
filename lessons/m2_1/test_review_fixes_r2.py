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


def test_a_failing_step_without_a_step_key_is_step_failed_not_a_key_error():
    out = pe.execute_plan(None, [{"tool": "t", "description": "d"}], {"t": lambda: 1 / 0}, model="m",
                          approve=lambda p: True)
    assert out["status"] == "step_failed"


@pytest.mark.parametrize("bad_step", [{"tool": None, "description": "d"}, {"step": "1", "tool": None},
                                      {"step": True, "tool": None}])
def test_make_plan_requires_an_integer_step_number(bad_step):
    import json
    from fakes import reply, text
    c = FakeClient([reply(text(json.dumps([bad_step])))])
    with pytest.raises(pe.PlanError):
        pe.make_plan(c, "g", ["t"], model="m")
