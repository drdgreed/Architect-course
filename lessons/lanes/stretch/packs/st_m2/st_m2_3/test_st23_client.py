"""ST-2.3 client tests: every failure mode becomes an ok=False result, with bounded retries. Offline, fake clock."""
import itertools

import pytest

from agent_service import AgentService, InProcessTransport, RemoteAgent, TransportError, TransportTimeout
from fakes import FakeBudget, FakeClock, ScriptedTransport, SpecialistWorker, good_reply

CTX = {"customer_id": "C-100"}
TASK = {"question": "refund window?"}


def make(script=None, clock=None, cost_s=0.0, **kw):
    clock = clock or FakeClock()
    tr = ScriptedTransport(script or [TransportTimeout("slow")], clock, cost_s)
    ids = itertools.count(1)
    agent = RemoteAgent("policy_agent", tr, "t0ken", sleep=clock.sleep, clock=clock,
                        new_id=lambda: "id-%d" % next(ids), **kw)
    return agent, tr, clock


def replies_matching_id(n=1):
    return [good_reply("id-%d" % i) for i in range(1, n + 1)]


def test_remote_agent_has_the_worker_interface_and_returns_the_six_keys():
    agent, tr, _ = make([good_reply("id-1", answer="30 days")])
    res = agent.run(TASK, CTX)
    assert agent.name == "policy_agent"
    assert set(res) == {"agent", "ok", "answer", "confidence", "needs_human", "data"}
    assert res["ok"] and res["answer"] == "30 days"
    req = tr.requests[0]
    assert req["path"] == "/tasks" and req["headers"]["X-Agent-Token"] == "t0ken"
    assert req["body"]["customer_id"] == "C-100" and req["body"]["task"] == TASK


def test_end_to_end_against_the_real_service_in_process():
    svc = AgentService(SpecialistWorker(), token="t0ken")
    agent = RemoteAgent("policy_agent", InProcessTransport(svc), "t0ken")
    res = agent.run(TASK, CTX)
    assert res["ok"] and res["answer"].startswith("Policy says")
    assert RemoteAgent("policy_agent", InProcessTransport(svc), "wrong").run(TASK, CTX)["data"]["error"] == "http_403"


def test_a_timeout_is_retried_with_exponential_backoff_then_reported():
    agent, tr, clock = make([TransportTimeout("slow")], max_attempts=3, backoff_s=0.5)
    res = agent.run(TASK, CTX)
    assert not res["ok"] and res["needs_human"] and res["data"]["error"] == "timeout"
    assert len(tr.requests) == 3
    assert clock.sleeps == [0.5, 1.0]  # no sleep after the last attempt


def test_every_retry_reuses_the_same_task_id_so_the_service_can_deduplicate():
    agent, tr, _ = make([TransportTimeout("x"), (503, {}), good_reply("id-1")], max_attempts=3)
    res = agent.run(TASK, CTX)
    assert res["ok"]
    assert {r["body"]["task_id"] for r in tr.requests} == {"id-1"}
    agent.run(TASK, CTX)  # a new call gets a new id
    assert tr.requests[-1]["body"]["task_id"] == "id-2"


def test_a_slow_service_that_replies_late_cannot_run_the_client_past_its_deadline():
    agent, tr, clock = make([TransportTimeout("slow")], cost_s=2.0, max_attempts=10, backoff_s=1.0, deadline_s=6.0)
    res = agent.run(TASK, CTX)
    assert not res["ok"]
    assert clock.t <= 6.0 + 2.0  # the last attempt may overrun by at most one timeout
    assert len(tr.requests) < 10


def test_each_attempt_gets_a_timeout_no_longer_than_the_time_left():
    agent, tr, _ = make([TransportTimeout("slow")], cost_s=2.0, max_attempts=5, backoff_s=0.0, timeout_s=2.0, deadline_s=5.0)
    agent.run(TASK, CTX)
    assert [r["timeout"] for r in tr.requests] == pytest.approx([2.0, 2.0, 1.0])  # the last one is what is left


@pytest.mark.parametrize("status", [400, 403, 404, 413, 422, 500])
def test_client_errors_and_worker_crashes_are_not_retried(status):
    agent, tr, clock = make([(status, {"error": {"type": "x", "message": "m"}})])
    res = agent.run(TASK, CTX)
    assert len(tr.requests) == 1 and clock.sleeps == []
    assert not res["ok"] and res["needs_human"] and res["data"]["error"] == "http_%d" % status


# Replaced after review (R-lanesb-08): this used to assert that 502 is retried. A 502 means the worker already
# ran, so retrying re-runs a task that may have side effects. Only 503 (busy) is retried now.
def test_busy_is_retried():
    agent, tr, _ = make([(503, {}), good_reply("id-1")])
    assert agent.run(TASK, CTX)["ok"] and len(tr.requests) == 2


def test_bad_gateway_is_not_retried():
    agent, tr, _ = make([(502, {}), good_reply("id-1")])
    res = agent.run(TASK, CTX)
    assert not res["ok"] and res["data"]["error"] == "http_502" and len(tr.requests) == 1


def test_unreachable_service_is_reported_not_raised():
    agent, tr, _ = make([TransportError("connection refused")], max_attempts=2)
    res = agent.run(TASK, CTX)
    assert res["data"]["error"] == "unreachable" and not res["ok"]


@pytest.mark.parametrize("script", [
    [("raw", 200, b"<html>gateway</html>")],
    [("raw", 200, b'{"task_id": "id-1"}')],
    [(200, {"task_id": "other", "result": {}})],
    [(200, {"task_id": "id-1", "result": {"agent": "policy_agent", "ok": True}})],
    [(200, {"task_id": "id-1", "result": {"agent": "order_agent", "ok": True, "answer": "", "confidence": 1,
                                         "needs_human": False, "data": {}}})],
    [(200, {"task_id": "id-1", "result": {"agent": "policy_agent", "ok": True, "answer": "", "confidence": 1,
                                         "needs_human": False, "data": {}, "extra": "field"}})],
])
def test_a_reply_with_the_wrong_shape_task_id_or_agent_is_rejected(script):
    agent, _, _ = make(script)
    res = agent.run(TASK, CTX)
    assert not res["ok"] and res["data"]["error"] == "bad_response"


def test_circuit_opens_after_consecutive_failures_and_stops_calling():
    agent, tr, clock = make([TransportError("down")], max_attempts=1, breaker_threshold=3, breaker_cooldown_s=30)
    for _ in range(3):
        agent.run(TASK, CTX)
    n = len(tr.requests)
    res = agent.run(TASK, CTX)
    assert res["data"]["error"] == "circuit_open" and len(tr.requests) == n
    clock.t += 31  # cooldown over: one probe goes through
    tr.script = [good_reply("id-4")]
    assert agent.run(TASK, CTX)["ok"] and len(tr.requests) == n + 1
    tr.script = [good_reply("id-5")]
    assert agent.run(TASK, CTX)["ok"]  # the breaker closed again


def test_a_failed_probe_reopens_the_circuit_at_once():
    agent, tr, clock = make([TransportError("down")], max_attempts=1, breaker_threshold=2, breaker_cooldown_s=10)
    agent.run(TASK, CTX)
    agent.run(TASK, CTX)
    clock.t += 11
    agent.run(TASK, CTX)  # probe fails
    assert agent.run(TASK, CTX)["data"]["error"] == "circuit_open"


def test_a_worker_that_answers_ok_false_does_not_trip_the_breaker():
    reply = (200, {"task_id": "x", "result": {"agent": "policy_agent", "ok": False, "answer": "", "confidence": 0.0,
                                              "needs_human": True, "data": {}}})
    agent, tr, _ = make([reply], breaker_threshold=2)
    for i in range(1, 5):
        tr.script = [(200, dict(reply[1], task_id="id-%d" % i))]
        res = agent.run(TASK, CTX)
        assert res["data"].get("error") != "circuit_open"


def test_a_remote_call_takes_one_turn_from_the_callers_budget():
    agent, tr, _ = make([good_reply("id-1"), good_reply("id-2")])
    b = FakeBudget(turns=1)
    agent.run(TASK, dict(CTX, budget=b))
    assert b.turns == 1
    with pytest.raises(RuntimeError):  # the cap error from the budget is the planner's to handle, not swallowed
        agent.run(TASK, dict(CTX, budget=b))
    assert len(tr.requests) == 1  # and no request was sent once the cap said stop


# ---- review fixes (R-lanesb-08, 10) ----------------------------------------------------------------
def test_a_malformed_worker_runs_once_per_logical_call_through_the_real_service():
    svc = AgentService(SpecialistWorker("malformed"), token="t0ken")
    agent = RemoteAgent("policy_agent", InProcessTransport(svc), "t0ken", max_attempts=3, sleep=lambda s: None)
    res = agent.run(TASK, CTX)
    assert res["data"]["error"] == "http_502"
    assert len(svc.worker.runs) == 1


def test_caller_bugs_do_not_open_the_breaker_for_other_callers():
    agent, tr, _ = make([(422, {"error": {}})], breaker_threshold=3)
    for _ in range(5):
        assert agent.run(TASK, CTX)["data"]["error"] == "http_422"
    tr.script = [good_reply("id-6")]
    assert agent.run(TASK, CTX)["ok"]  # not circuit_open


def test_server_errors_still_open_the_breaker():
    agent, tr, _ = make([(500, {"error": {}})], breaker_threshold=3)
    for _ in range(3):
        agent.run(TASK, CTX)
    assert agent.run(TASK, CTX)["data"]["error"] == "circuit_open"


def test_a_deeply_nested_reply_is_a_bad_response_not_a_recursion_error():
    agent, tr, _ = make([("raw", 200, b"[" * 20000)])
    out = agent.run({"question": "q"}, CTX)
    assert out["data"]["error"] == "bad_response" and out["ok"] is False
    assert agent._failures == 1   # the breaker counted it
