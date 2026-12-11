"""Round 2 regression tests for M3.3 (R2-lessons-m2-m3a-10, 17)."""
import json

import pytest

from recovery import TurnBudget, retry_with_backoff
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


def test_a_fork_is_on_disk_before_the_agent_runs(tmp_path):
    path = str(tmp_path / "s.json")
    run = ResumableRun(path, Agent())
    run.start("t1", "go")
    seen = {}

    def spy(prompt, resume=None, fork=False):
        seen.update(json.load(open(path)))  # what a crash right now would leave behind
        return {"session_id": "S9", "result": "ok", "subtype": "success"}
    run.agent_fn = spy
    run.fork("t1", "t2", "branch")
    assert seen["t2"]["status"] == "started"


def test_a_resume_marks_the_task_started_on_disk_before_the_run(tmp_path):
    path = str(tmp_path / "s.json")
    run = ResumableRun(path, Agent([{"session_id": "S1", "result": "", "subtype": "error_max_turns"}]))
    run.start("t1", "go")
    seen = {}

    def spy(prompt, resume=None, fork=False):
        seen.update(json.load(open(path)))
        raise KeyboardInterrupt()  # a crash that is not an Exception: nothing after it runs
    run.agent_fn = spy
    with pytest.raises(KeyboardInterrupt):
        run.resume("t1", "again")
    assert seen["t1"]["status"] == "started"
    assert json.load(open(path))["t1"]["status"] == "started"
    with pytest.raises(RuntimeError):
        ResumableRun(path, Agent()).start("t1", "again")  # start refuses a task that may have partly run


# --- 17 ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("jitter", [1.5, -0.1, float("nan"), True, "0.5", None])
def test_jitter_outside_zero_to_one_is_rejected(jitter):
    with pytest.raises(ValueError):
        retry_with_backoff(lambda: 1, jitter=jitter)


def test_a_valid_jitter_never_gives_a_negative_delay():
    slept = []

    def fail():
        raise_retryable()
    from recovery import RetryableError

    def raise_retryable():
        raise RetryableError("x")
    with pytest.raises(RetryableError):
        retry_with_backoff(fail, attempts=3, base=1.0, sleep=slept.append, jitter=1.0, rand=lambda: 1.0)
    assert all(s >= 0 for s in slept)


@pytest.mark.parametrize("turns,cost", [(None, 1.0), (3, None), (3, float("nan")), (0, 1.0), (True, 1.0),
                                        (3, 0), (3, -1.0), (3, float("inf")), ("3", 1.0), (3, True)])
def test_turn_budget_rejects_a_cap_that_would_switch_the_limit_off(turns, cost):
    with pytest.raises(ValueError):
        TurnBudget(turns, cost)


def test_turn_budget_with_good_caps_still_stops():
    b = TurnBudget(2, 1.0)
    assert b.charge(0.1) is None and b.charge(0.1) is None and b.charge(0.1) == "max_turns"


@pytest.mark.parametrize("bad", [float("nan"), -1.0, float("inf"), True, "5", None])
def test_a_bad_rescheduling_time_is_an_error_not_a_wait_forever(bad):
    with pytest.raises(ValueError):
        decide("rescheduling", rescheduling_s=bad)
    with pytest.raises(ValueError):
        decide("rescheduling", max_rescheduling_s=bad)


def test_decide_still_waits_and_escalates_on_good_numbers():
    assert decide("rescheduling", rescheduling_s=10) == "wait"
    assert decide("rescheduling", rescheduling_s=999) == "escalate"
