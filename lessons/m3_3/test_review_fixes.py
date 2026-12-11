# Regression tests for the code-review findings on M3.3 (R-M2M3A-40 to 47).
import threading
from unittest import mock

import pytest

from chaos import FlakyTool, handle_request
from recovery import (CircuitBreaker, CircuitOpen, IdempotentStore, RetryableError, TurnBudget,
                      retry_with_backoff, run_saga)
from resumable import ResumableRun
from session_watch import budget_amount
from taxonomy import classify


def boom():
    raise RuntimeError("down")


# --- R-M2M3A-40 --------------------------------------------------------------------------------
def test_a_breaker_built_with_the_default_clock_recovers():
    cb = CircuitBreaker(failure_threshold=1, reset_after=30)  # no clock injected
    with mock.patch("time.monotonic", return_value=1000.0):
        with pytest.raises(RuntimeError):
            cb.call(boom)
        assert cb.state == "open"
    with mock.patch("time.monotonic", return_value=1031.0):
        assert cb.state == "half_open"
        assert cb.call(lambda: "ok") == "ok" and cb.state == "closed"


# --- R-M2M3A-41 --------------------------------------------------------------------------------
def test_bad_caller_input_does_not_trip_the_breaker():
    cb = CircuitBreaker(failure_threshold=1, clock=lambda: 0.0)
    with pytest.raises(ValueError):
        cb.call(lambda: (_ for _ in ()).throw(ValueError("bad input")))
    assert cb.failures == 0 and cb.state == "closed"


def test_a_half_open_probe_makes_exactly_one_tool_call():
    now = {"t": 0.0}
    cb = CircuitBreaker(failure_threshold=1, reset_after=10, clock=lambda: now["t"])
    tool = FlakyTool(["error"])
    handle_request(tool, cb, attempts=3, sleep=lambda s: None)
    assert cb.state == "open" and tool.calls == 3
    now["t"] = 11
    handle_request(tool, cb, attempts=3, sleep=lambda s: None)
    assert tool.calls == 4  # the probe was one attempt, not three


def test_only_one_probe_runs_at_a_time():
    now = {"t": 0.0}
    cb = CircuitBreaker(failure_threshold=1, reset_after=1, clock=lambda: now["t"])
    with pytest.raises(RuntimeError):
        cb.call(boom)
    now["t"] = 5
    release, entered, results = threading.Event(), threading.Event(), []

    def slow():
        entered.set()
        release.wait(2)
        return "ok"
    t = threading.Thread(target=lambda: results.append(cb.call(slow)))
    t.start()
    entered.wait(2)
    with pytest.raises(CircuitOpen):
        cb.call(lambda: "second caller")
    release.set()
    t.join()
    assert results == ["ok"] and cb.state == "closed"


# --- R-M2M3A-42 --------------------------------------------------------------------------------
def test_default_backoff_really_sleeps():
    slept = []
    with mock.patch("time.sleep", side_effect=slept.append):
        with pytest.raises(RetryableError):
            retry_with_backoff(lambda: (_ for _ in ()).throw(RetryableError("x")), attempts=3, base=0.5)
    assert slept == [0.5, 1.0]


@pytest.mark.parametrize("n", [0, -1, True, 1.5])
def test_attempts_below_one_is_a_value_error_not_an_assert(n):
    with pytest.raises(ValueError):
        retry_with_backoff(lambda: "x", attempts=n)


def test_delay_is_capped_and_jitter_only_shortens_it():
    waits = []
    with pytest.raises(RetryableError):
        retry_with_backoff(lambda: (_ for _ in ()).throw(RetryableError("x")), attempts=8, base=1, factor=10,
                           sleep=waits.append, max_delay=5.0, jitter=0.5, rand=lambda: 1.0)
    assert max(waits) <= 5.0 and waits[-1] == 2.5


# --- R-M2M3A-43 --------------------------------------------------------------------------------
def test_a_failing_undo_does_not_stop_the_other_undos_or_hide_the_error():
    undone = []

    def bad_undo():
        raise RuntimeError("undo failed")
    steps = [(lambda: None, lambda: undone.append("A")), (lambda: None, bad_undo),
             (lambda: (_ for _ in ()).throw(RuntimeError("C failed")), lambda: None)]
    r = run_saga(steps)
    assert undone == ["A"] and r["ok"] is False and r["error"] == "C failed"
    assert r["compensated"] == 1 and r["compensation_errors"] == ["undo failed"]


# --- R-M2M3A-44 --------------------------------------------------------------------------------
def test_threads_with_one_key_run_the_effect_once():
    store, ran, barrier = IdempotentStore(), [], threading.Barrier(5)

    def effect():
        ran.append(1)
        return "R"

    def go():
        barrier.wait()
        store.run_once("k", effect)
    ts = [threading.Thread(target=go) for _ in range(5)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(ran) == 1


def test_a_file_backed_store_survives_a_restart(tmp_path):
    path = str(tmp_path / "idem.json")
    IdempotentStore(path).run_once("refund:1", lambda: "R1")
    assert IdempotentStore(path).run_once("refund:1", lambda: "R2") == "R1"


# --- R-M2M3A-45 --------------------------------------------------------------------------------
class FakeAgent:
    def __init__(self, script):
        self.script, self.calls = list(script), []

    def __call__(self, prompt, resume=None, fork=False):
        self.calls.append((prompt, resume))
        step = self.script.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step


def test_start_after_a_turn_cap_resumes_the_saved_session(tmp_path):
    agent = FakeAgent([{"session_id": "S1", "result": "", "subtype": "error_max_turns"},
                       {"session_id": "S1", "result": "ok", "subtype": "success"}])
    run = ResumableRun(str(tmp_path / "s.json"), agent)
    run.start("t", "go")
    run.start("t", "go again")
    assert agent.calls[1][1] == "S1"


def test_start_on_a_task_that_may_have_partly_run_refuses(tmp_path):
    path = str(tmp_path / "s.json")
    agent = FakeAgent([KeyboardInterrupt()])
    run = ResumableRun(path, agent)
    with pytest.raises(KeyboardInterrupt):
        run.start("t", "go")
    with pytest.raises(RuntimeError):
        ResumableRun(path, FakeAgent([])).start("t", "go")


def test_an_error_result_without_a_session_id_keeps_the_recorded_one(tmp_path):
    agent = FakeAgent([{"session_id": "S1", "result": "", "subtype": "error_max_turns"},
                       {"result": "", "subtype": "error_during_execution"}])
    run = ResumableRun(str(tmp_path / "s.json"), agent)
    run.start("t", "go")
    out = run.resume("t", "again")
    assert out["session_id"] == "S1" and out["status"] == "error_during_execution"


def test_fork_never_overwrites_and_results_are_copies(tmp_path):
    agent = FakeAgent([{"session_id": "S1", "result": "", "subtype": "success"},
                       {"session_id": "S2", "result": "", "subtype": "success"}])
    run = ResumableRun(str(tmp_path / "s.json"), agent)
    out = run.start("t", "go")
    out["status"] = "tampered"
    assert run.state["t"]["status"] == "success"
    run.fork("t", "t2", "x")
    with pytest.raises(ValueError):
        run.fork("t", "t2", "x")


# --- R-M2M3A-46 --------------------------------------------------------------------------------
def call(name, args="x", result="ok", write=True, error=""):
    return {"type": "tool_call", "name": name, "args": args, "result": result, "write": write, "error": error}


def test_a_write_that_timed_out_then_succeeded_is_not_a_partial_failure():
    found = classify([call("charge", result="timeout"), call("charge", result="ok")])
    assert "tool_timeout" in found and "partial_failure" not in found


def test_two_different_writes_that_disagree_are_still_a_partial_failure():
    assert "partial_failure" in classify([call("charge"), call("ship", result="error", error="500")])


def test_an_error_of_none_does_not_crash_the_classifier():
    assert classify([call("db", result="error", error=None)]) == {"tool_failure"}


# --- R-M2M3A-47 --------------------------------------------------------------------------------
@pytest.mark.parametrize("cost", [float("nan"), -1.0, float("inf"), True])
def test_turn_budget_rejects_non_finite_or_negative_costs(cost):
    with pytest.raises(ValueError):
        TurnBudget(3, 1.0).charge(cost)


def test_budget_amount_is_exact_to_the_cent():
    assert budget_amount(1.005 * 0 + 0.29) == "29"
    for bad in (0.005, 1.005, 0.025, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            budget_amount(bad)
