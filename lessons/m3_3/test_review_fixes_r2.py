"""Round 2 regression tests for M3.3 (R2-lessons-m2-m3a-10, 17)."""

import pytest

from recovery import TurnBudget
from resumable import ResumableRun
from session_watch import decide


class Agent:
    def __init__(self, script=None):
        self.script, self.calls = list(script or []), []

    def __call__(self, prompt, resume=None, fork=False):
        self.calls.append((prompt, resume))
        if self.script:
            step = self.script.pop(0)
            if isinstance(step, BaseException):
                raise step
            return step
        return {"session_id": "S%d" % len(self.calls), "result": "did " + prompt, "subtype": "success"}


# --- 10 ----------------------------------------------------------------------------------------------------
def test_reusing_a_finished_task_id_with_a_different_prompt_is_a_conflict(tmp_path):
    agent = Agent()
    run = ResumableRun(str(tmp_path / "s.json"), agent)
    run.start("t1", "refund ORD-1")
    with pytest.raises(ValueError):
        run.start("t1", "refund ORD-2")
    assert len(agent.calls) == 1


def test_the_same_prompt_on_a_finished_task_still_replays_without_a_call(tmp_path):
    agent = Agent()
    run = ResumableRun(str(tmp_path / "s.json"), agent)
    first = run.start("t1", "refund ORD-1")
    assert run.start("t1", "refund ORD-1")["result"] == first["result"] and len(agent.calls) == 1






# --- 17 ----------------------------------------------------------------------------------------------------






def test_turn_budget_with_good_caps_still_stops():
    b = TurnBudget(2, 1.0)
    assert b.charge(0.1) is None and b.charge(0.1) is None and b.charge(0.1) == "max_turns"




def test_decide_still_waits_and_escalates_on_good_numbers():
    assert decide("rescheduling", rescheduling_s=10) == "wait"
    assert decide("rescheduling", rescheduling_s=999) == "escalate"
