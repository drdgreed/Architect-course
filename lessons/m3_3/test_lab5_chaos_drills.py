# Acceptance tests for M3.3 Lab 5: chaos drills and the escalation contract.
from chaos import FlakyTool, handle_request
from recovery import CircuitBreaker

CONTRACT = {"status", "reason", "attempts", "last_error", "recommended_action"}


def fresh_breaker(threshold=2):
    return CircuitBreaker(failure_threshold=threshold, reset_after=60, clock=lambda: 0.0)


def test_two_transient_failures_do_not_take_down_the_request():
    tool = FlakyTool(["error", "timeout", "ok"])
    assert handle_request(tool, fresh_breaker(), attempts=3) == {"status": "ok", "value": 42}
    assert tool.calls == 3


def test_garbage_output_counts_as_a_failure_and_is_retried():
    tool = FlakyTool(["garbage", "ok"])
    assert handle_request(tool, fresh_breaker(), attempts=3)["status"] == "ok"


def test_a_dead_tool_escalates_with_every_contract_field():
    tool = FlakyTool(["error"])
    r = handle_request(tool, fresh_breaker(threshold=5), attempts=3)
    assert r["status"] == "escalated" and CONTRACT <= set(r)
    assert r["attempts"] == 3 and r["last_error"] == "503"


def test_breaker_stops_hammering_a_dead_tool_across_requests():
    tool, breaker = FlakyTool(["error"]), fresh_breaker(threshold=2)
    results = [handle_request(tool, breaker, attempts=2) for _ in range(6)]
    assert [r["status"] for r in results[:2]] == ["escalated", "escalated"]
    assert all(r["status"] == "degraded" and r["reason"] == "circuit_open" for r in results[2:])
    assert tool.calls == 4  # two requests x two attempts, then the breaker shielded the tool
    assert all(CONTRACT <= set(r) for r in results[2:])
