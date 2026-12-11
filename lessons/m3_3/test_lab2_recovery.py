# Acceptance tests for M3.3 Lab 2: recovery primitives. Time is injected; nothing sleeps.
import pytest

from recovery import (CircuitBreaker, CircuitOpen, IdempotentStore, RetryableError, TurnBudget,
                      retry_with_backoff, run_saga)


def test_retry_succeeds_after_transient_failures_with_exponential_waits():
    calls, waits = {"n": 0}, []

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RetryableError("429")
        return "ok"

    assert retry_with_backoff(flaky, attempts=4, base=0.5, sleep=waits.append) == "ok"
    assert waits == [0.5, 1.0]


def test_retry_gives_up_after_the_last_attempt_without_a_trailing_sleep():
    waits = []
    with pytest.raises(RetryableError):
        retry_with_backoff(lambda: (_ for _ in ()).throw(RetryableError("x")), attempts=3, sleep=waits.append)
    assert len(waits) == 2


def test_non_retryable_errors_are_not_retried():
    calls = {"n": 0}

    def bad():
        calls["n"] += 1
        raise ValueError("invalid_argument")

    with pytest.raises(ValueError):
        retry_with_backoff(bad, attempts=5)
    assert calls["n"] == 1


def test_breaker_opens_then_half_opens_then_closes():
    now = {"t": 0.0}
    cb = CircuitBreaker(failure_threshold=2, reset_after=30, clock=lambda: now["t"])

    def boom():
        raise RuntimeError("down")

    for _ in range(2):
        with pytest.raises(RuntimeError):
            cb.call(boom)
    assert cb.state == "open"
    with pytest.raises(CircuitOpen):
        cb.call(lambda: "never runs")
    now["t"] = 31
    assert cb.state == "half_open"
    assert cb.call(lambda: "ok") == "ok" and cb.state == "closed"


def test_failed_probe_in_half_open_reopens_immediately():
    now = {"t": 0.0}
    cb = CircuitBreaker(failure_threshold=1, reset_after=10, clock=lambda: now["t"])
    with pytest.raises(RuntimeError):
        cb.call(lambda: (_ for _ in ()).throw(RuntimeError("x")))
    now["t"] = 11
    with pytest.raises(RuntimeError):
        cb.call(lambda: (_ for _ in ()).throw(RuntimeError("x")))
    assert cb.state == "open"


def test_turn_budget_stops_on_turns_or_cost():
    b = TurnBudget(max_turns=2, max_cost_usd=1.0)
    assert b.charge(0.1) is None and b.charge(0.1) is None
    assert b.charge(0.1) == "max_turns"
    assert TurnBudget(10, 0.5).charge(0.6) == "max_budget"


def test_idempotent_effect_runs_once_per_key():
    store, sent = IdempotentStore(), []
    for _ in range(3):
        store.run_once("refund:ORD-1:40", lambda: sent.append("refund") or "R1")
    assert sent == ["refund"]
    assert store.run_once("refund:ORD-1:40", lambda: "R2") == "R1"
    assert store.run_once("refund:ORD-2:40", lambda: "R3") == "R3"


def test_saga_compensates_completed_steps_in_reverse_order():
    log = []
    steps = [
        (lambda: log.append("reserve"), lambda: log.append("unreserve")),
        (lambda: log.append("charge"), lambda: log.append("refund")),
        (lambda: (_ for _ in ()).throw(RuntimeError("ship failed")), lambda: log.append("never")),
    ]
    r = run_saga(steps)
    assert r == {"ok": False, "error": "ship failed", "compensated": 2}
    assert log == ["reserve", "charge", "refund", "unreserve"]
