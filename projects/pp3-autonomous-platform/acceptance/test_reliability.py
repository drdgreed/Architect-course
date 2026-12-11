"""Failure recovery (MLO-7): retries, breaker, checkpoints, fallback, resume, idempotency, the chaos drill."""
import os

import pytest

from coc_platform.executor import Platform, Request
from coc_platform.reliability import (CheckpointStore, CircuitBreaker, CircuitOpen, PermanentError, RetryableError,
                                      SimulatedCrash, retry_with_backoff)


# ---- primitives ------------------------------------------------------------------------------------------------
def test_retry_succeeds_after_transient_failures_with_exponential_sleeps():
    calls, sleeps = {"n": 0}, []

    def fn():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RetryableError("503")
        return "ok"

    assert retry_with_backoff(fn, attempts=4, base=0.5, factor=2.0, sleep=sleeps.append) == "ok"
    assert calls["n"] == 3 and sleeps == [0.5, 1.0]


def test_retry_does_not_retry_permanent_errors():
    calls = {"n": 0}

    def fn():
        calls["n"] += 1
        raise PermanentError("not_found")

    with pytest.raises(PermanentError):
        retry_with_backoff(fn, attempts=5, sleep=lambda s: None)
    assert calls["n"] == 1  # a wrong implementation retries everything


def test_retry_gives_up_and_raises_the_last_error():
    calls = {"n": 0}

    def fn():
        calls["n"] += 1
        raise RetryableError("try %d" % calls["n"])

    with pytest.raises(RetryableError, match="try 3"):
        retry_with_backoff(fn, attempts=3, sleep=lambda s: None)


def test_breaker_opens_after_threshold_and_fails_fast():
    t = {"now": 0.0}
    b = CircuitBreaker(failure_threshold=3, reset_after=10, clock=lambda: t["now"])
    calls = {"n": 0}

    def bad():
        calls["n"] += 1
        raise RetryableError("down")

    for _ in range(3):
        with pytest.raises(RetryableError):
            b.call(bad)
    assert b.state == "open"
    with pytest.raises(CircuitOpen):
        b.call(bad)
    assert calls["n"] == 3  # the fourth call never reached the service


def test_breaker_half_open_probe_closes_on_success_and_reopens_on_failure():
    t = {"now": 0.0}
    b = CircuitBreaker(failure_threshold=2, reset_after=10, clock=lambda: t["now"])

    def bad():
        raise RetryableError("down")

    for _ in range(2):
        with pytest.raises(RetryableError):
            b.call(bad)
    t["now"] = 11
    assert b.state == "half_open"
    with pytest.raises(RetryableError):
        b.call(bad)
    assert b.state == "open"  # one failed probe reopens at once, it does not need the full threshold again
    t["now"] = 30
    assert b.call(lambda: "ok") == "ok" and b.state == "closed"


def test_breaker_ignores_permanent_errors():
    b = CircuitBreaker(failure_threshold=2, reset_after=10, clock=lambda: 0.0)

    def refused():
        raise PermanentError("not_found")

    for _ in range(5):
        with pytest.raises(PermanentError):
            b.call(refused)
    assert b.state == "closed"  # a missing order is not an outage


def test_checkpoint_round_trip_and_missing(tmp_path):
    s = CheckpointStore(str(tmp_path / "cp"))
    assert s.load("nope") is None
    s.save("r1", {"request": {"request_id": "r1"}, "status": "running", "n": 2})
    assert s.load("r1")["n"] == 2
    s.save("r1", {"request": {"request_id": "r1"}, "status": "done"})
    assert s.load("r1")["status"] == "done"


def test_checkpoint_write_is_atomic_and_a_corrupt_file_is_an_error_not_a_new_request(tmp_path):
    # Replaces a test that asserted a corrupt file "reads as none". That made a damaged checkpoint look like a
    # request never seen, so the request ran again (R-PP3-16). Now the loader raises and the caller decides.
    from coc_platform.reliability import CheckpointCorrupt
    s = CheckpointStore(str(tmp_path / "cp"))
    s.save("r1", {"request": {"request_id": "r1"}, "status": "running"})
    assert not [f for f in os.listdir(s.dir) if f.endswith(".tmp")]
    with open(s._path("r1"), "w") as f:
        f.write("{half a file")
    with pytest.raises(CheckpointCorrupt):
        s.load("r1")


def test_checkpoint_incomplete_lists_only_unfinished(tmp_path):
    s = CheckpointStore(str(tmp_path / "cp"))
    s.save("a", {"request": {"request_id": "a"}, "status": "running"})
    s.save("b", {"request": {"request_id": "b"}, "status": "done"})
    s.save("c", {"request": {"request_id": "c"}, "status": "pending_approval"})
    assert sorted(s.incomplete()) == ["a", "c"]


# ---- the platform under failure --------------------------------------------------------------------------------
def test_knowledge_fallback_when_primary_tool_is_down(make):
    platform, server, _ = make()
    server.fail_always.add("kb_search")
    out = platform.handle(Request("r1", "cust-0001", "What is your refund policy?"))
    assert out.status == "resolved" and any("kb_faq" in f for f in out.flags)
    assert "kb_faq" in [c["name"] for c in server.calls]


def test_breaker_trips_across_requests_then_fails_fast(make):
    platform, server, _ = make()
    server.fail_always.add("kb_search")
    for i in range(3):
        platform.handle(Request("t%d" % i, "cust-0001", "What is your refund policy?"))
    assert platform.breakers["kb_search"].state == "open"
    before = [c["name"] for c in server.calls].count("kb_search")
    out = platform.handle(Request("t9", "cust-0001", "What is your refund policy?"))
    assert out.status == "resolved"  # the fallback still answers
    assert [c["name"] for c in server.calls].count("kb_search") == before


def test_flaky_tool_is_retried(make):
    platform, server, _ = make()
    server.fail_next["get_order"] = 2
    out = platform.handle(Request("r2", "cust-0002", "Where is my order ORD-2002?"))
    assert out.status == "resolved"
    assert [c["name"] for c in server.calls].count("get_order") == 3


def test_permanent_refusal_is_not_retried(make):
    platform, server, _ = make()
    out = platform.handle(Request("r3", "cust-0001", "Where is my order ORD-9999?"))
    assert out.status == "escalated"
    assert [c["name"] for c in server.calls].count("get_order") == 1


def test_tool_with_no_fallback_escalates_when_down(make):
    platform, server, _ = make()
    server.fail_always.add("get_order")
    out = platform.handle(Request("r4", "cust-0002", "Where is my order ORD-2002?"))
    assert out.status == "escalated" and "ORD-2002" not in out.reply


def test_drafting_model_outage_sends_a_template_reply(make):
    platform, server, model = make()
    model.fail["comms"] = -1
    out = platform.handle(Request("r5", "cust-0002", "Where is my order ORD-2002?"))
    assert out.status == "resolved" and "template_fallback" in out.flags and "ORD-2002" in out.reply


def test_planner_outage_escalates(make):
    platform, server, model = make()
    model.fail["planner"] = -1
    out = platform.handle(Request("r6", "cust-0002", "Where is my order ORD-2002?"))
    assert out.status == "escalated" and out.reason == "planner_unavailable" and server.calls == []


def test_transient_model_error_is_retried(make):
    platform, server, model = make()
    model.fail["planner"] = 2
    out = platform.handle(Request("r7", "cust-0002", "Where is my order ORD-2002?"))
    assert out.status == "resolved" and model.count("planner") == 3


def test_kill_after_side_effect_then_resume_pays_exactly_once(make, world):
    platform, server, _ = make()
    server.crash_after_effect.add("issue_refund")
    with pytest.raises(SimulatedCrash):
        platform.handle(Request("k1", "cust-0008", "Please refund order ORD-2008."))
    assert len(server.refunds) == 1  # the money moved before the process died
    fresh = Platform(_new_model(), server, platform.store.dir, config=platform.cfg, sleep=lambda s: None)
    out = fresh.resume("k1")
    assert out.status == "resolved" and len(server.refunds) == 1  # same idempotency key, no second payment
    assert [c["name"] for c in server.calls].count("get_order") == 1  # finished steps are not repeated


def test_resume_of_finished_request_returns_the_stored_outcome(make):
    platform, server, model = make()
    first = platform.handle(Request("k2", "cust-0002", "Where is my order ORD-2002?"))
    calls = len(server.calls)
    again = platform.resume("k2")
    assert again.reply == first.reply and len(server.calls) == calls


def test_submitting_the_same_request_id_twice_does_not_act_twice(make):
    platform, server, model = make()
    platform.handle(Request("dup", "cust-0008", "Please refund order ORD-2008."))
    platform.handle(Request("dup", "cust-0008", "Please refund order ORD-2008."))
    assert len(server.refunds) == 1


def test_resume_unknown_request_raises(make):
    platform, _, _ = make()
    with pytest.raises(KeyError):
        platform.resume("never-seen")


def test_server_idempotency_key_makes_a_write_safe_to_repeat(world):
    from coc_platform.tools import ToolServer
    s = ToolServer(world)
    a = s.call("issue_refund", {"order_id": "ORD-2008", "customer_id": "cust-0008", "amount": 10.0}, "k")
    b = s.call("issue_refund", {"order_id": "ORD-2008", "customer_id": "cust-0008", "amount": 10.0}, "k")
    assert len(s.refunds) == 1 and a["refund_id"] == b["refund_id"] and b["duplicate"] is True


def test_chaos_drill_passes(world):
    from coc_platform import chaos
    from coc_platform.wiring import build
    results = chaos.run_drill(build, world)
    assert len(results) >= 6
    assert all({"scenario", "passed"} <= set(r) for r in results)
    failed = [r for r in results if not r["passed"]]
    assert not failed, failed


def _new_model():
    from fakes import FakeModel
    return FakeModel()
