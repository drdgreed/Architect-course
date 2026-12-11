"""ST-2.3 contract tests: the contract must describe what the service and client actually do. Offline."""
import json
import os

import pytest

from agent_service import AgentService, MAX_BODY_BYTES, RemoteAgent, handle_request
from fakes import FakeClock, ScriptedTransport, SpecialistWorker

LAB_DIR = os.path.abspath(os.environ.get("LAB_DIR", "."))
SECTIONS = ["id", "agent", "version", "input", "output", "failure_modes", "hitl_triggers", "sla",
            "audit_logging", "trust_boundary", "transport"]


@pytest.fixture(scope="module")
def contract():
    with open(os.path.join(LAB_DIR, "contract.json")) as f:
        return json.load(f)


def observed_statuses():
    """Drive the service through every kind of request and collect the statuses it really emits."""
    h = {"X-Agent-Token": "t"}
    ok = json.dumps({"task_id": "a", "customer_id": "C", "task": {}}).encode()
    seen = set()

    def run(svc, *a):
        seen.add(handle_request(svc, *a)[0])

    svc = AgentService(SpecialistWorker(), token="t", max_in_flight=1)
    run(svc, "GET", "/health", b"", {})
    run(svc, "GET", "/descriptor", b"", h)
    run(svc, "POST", "/tasks", ok, {})
    run(svc, "GET", "/nope", b"", h)
    run(svc, "GET", "/tasks", b"", h)
    run(svc, "POST", "/tasks", b"x" * (MAX_BODY_BYTES + 1), h)
    run(svc, "POST", "/tasks", b"{bad", h)
    run(svc, "POST", "/tasks", b"[]", h)
    run(svc, "POST", "/tasks", ok, h)
    run(svc, "POST", "/tasks", json.dumps({"task_id": "a", "customer_id": "C", "task": {"x": 1}}).encode(), h)  # 409
    svc.in_flight = 1
    run(svc, "POST", "/tasks", json.dumps({"task_id": "b", "customer_id": "C", "task": {}}).encode(), h)
    run(AgentService(SpecialistWorker("raise"), token="t"), "POST", "/tasks", ok, h)
    run(AgentService(SpecialistWorker("malformed"), token="t"), "POST", "/tasks", ok, h)
    return seen


def test_contract_has_every_section(contract):
    for s in SECTIONS:
        assert s in contract, s
    assert len(contract["failure_modes"]) >= 6
    assert all("type" in f and "recovery" in f for f in contract["failure_modes"])
    assert all("condition" in t and "action" in t for t in contract["hitl_triggers"])
    assert 0 < contract["sla"]["max_cost_usd"] <= 0.25 and contract["sla"]["max_latency_p95_ms"] > 0
    assert "untrusted" in contract["trust_boundary"].lower() or "trusts nobody" in contract["trust_boundary"].lower()


def test_contract_statuses_equal_the_statuses_the_service_really_emits(contract):
    declared = set(contract["transport"]["statuses"])
    assert observed_statuses() == declared


def test_each_declared_error_status_appears_in_a_failure_mode(contract):
    text = json.dumps(contract["failure_modes"])
    for status in contract["transport"]["statuses"]:
        if status != 200:
            assert str(status) in text, status


def test_contract_retry_and_timeout_numbers_match_the_client_defaults(contract):
    t = contract["transport"]
    c = RemoteAgent("policy_agent", ScriptedTransport([(200, {})], FakeClock()), "x")
    assert t["timeout_s"] == c.timeout_s and t["max_attempts"] == c.max_attempts and t["deadline_s"] == c.deadline_s
    assert set(t["retry_statuses"]) == RemoteAgent.RETRY_STATUSES
    assert t["max_body_bytes"] == MAX_BODY_BYTES


def test_contract_deadline_fits_inside_the_latency_budget_story(contract):
    t = contract["transport"]
    assert t["timeout_s"] <= t["deadline_s"]
    assert t["max_attempts"] * t["timeout_s"] >= t["deadline_s"] / 2  # the deadline can actually be reached by retries
