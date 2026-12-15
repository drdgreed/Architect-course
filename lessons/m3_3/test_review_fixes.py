# Regression tests for the code-review findings on M3.3 (R-M2M3A-40 to 47).
import threading

import pytest

from recovery import CircuitBreaker, CircuitOpen, IdempotentStore, retry_with_backoff
from taxonomy import classify


def boom():
    raise RuntimeError("down")


# --- R-M2M3A-40 --------------------------------------------------------------------------------


# --- R-M2M3A-41 --------------------------------------------------------------------------------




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


@pytest.mark.parametrize("n", [0, -1, True, 1.5])
def test_attempts_below_one_is_a_value_error_not_an_assert(n):
    with pytest.raises(ValueError):
        retry_with_backoff(lambda: "x", attempts=n)




# --- R-M2M3A-43 --------------------------------------------------------------------------------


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










# --- R-M2M3A-46 --------------------------------------------------------------------------------
def call(name, args="x", result="ok", write=True, error=""):
    return {"type": "tool_call", "name": name, "args": args, "result": result, "write": write, "error": error}




def test_two_different_writes_that_disagree_are_still_a_partial_failure():
    assert "partial_failure" in classify([call("charge"), call("ship", result="error", error="500")])




# --- R-M2M3A-47 --------------------------------------------------------------------------------


