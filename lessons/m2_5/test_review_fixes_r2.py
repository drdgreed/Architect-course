"""Round 2 regression tests for M2.5 (R2-lessons-m2-m3a-06, 11, 20)."""
import json

import pytest

from contract_lint import lint_contract
from hitl_gate import RefundGate
from mcp_config_lint import lint_mcp_json


def args(**kw):
    base = dict(request_id="r1", order_id="ORD-1", amount=40.0, reason="damaged item", confidence=0.95)
    base.update(kw)
    return base


# --- 06: a cap that cannot be read must not switch the control off ------------------------------------








def test_without_a_map_the_gate_behaves_as_before_and_a_listed_order_still_works():
    assert RefundGate(limit=50).issue_refund(args())["status"] == "approved"
    gate = RefundGate(limit=50, order_values={"ORD-1": 100})
    assert gate.issue_refund(args())["status"] == "approved"
    assert gate.issue_refund(args(request_id="r2", amount=70.0))["status"] != "approved"  # only 60 remains


# --- 11: secrets in env and headers ----------------------------------------------------------------------
def mcp(**server):
    return json.dumps({"mcpServers": {"s": dict({"type": "stdio", "command": "x"}, **server)}})


@pytest.mark.parametrize("server", [
    {"env": {"API_KEY": "hunter2hunter2"}},
    {"type": "http", "url": "https://x.example/mcp", "headers": {"Authorization": "Bearer abcdefghijklmnopqrst ${X}"}},
    {"env": {"DB_PASSWORD": "pw-${ENV}-literal"}},
    {"type": "http", "url": "https://x.example/mcp", "headers": {"X-Api-Key": "literalvalue"}},
])
def test_a_literal_secret_in_a_secret_named_variable_is_flagged(server):
    assert lint_mcp_json(mcp(**server))


@pytest.mark.parametrize("server", [
    {"env": {"API_KEY": "${MY_KEY}", "COC_KB_DIR": "${COC_KB_DIR:-./kb}"}},
    {"type": "http", "url": "https://x.example/mcp", "headers": {"Authorization": "Bearer ${COC_TOKEN}"}},
])
def test_variable_only_secrets_and_ordinary_values_pass(server):
    assert lint_mcp_json(mcp(**server)) == []


# --- 20: contract SLA values --------------------------------------------------------------------------------
def good_contract():
    return {
        "id": "x", "input": {"schema": {"a": "string", "b": "string"}, "required": ["a"]},
        "output": {"schema": {"verdict": "string"}, "guarantees": ["g"]},
        "failure_modes": [{"type": "a", "recovery": "r"}, {"type": "b", "recovery": "r"}],
        "hitl_triggers": [{"condition": "c", "action": "a"}],
        "sla": {"max_latency_p95_ms": 8000, "max_cost_usd": 0.05},
        "audit_logging": ["log"], "trust_boundary": ["tb"],
    }


def test_the_good_contract_is_clean():
    assert lint_contract(good_contract()) == []


@pytest.mark.parametrize("key,value", [("max_cost_usd", "free"), ("max_latency_p95_ms", -5), ("max_cost_usd", True),
                                       ("max_cost_usd", float("nan")), ("max_latency_p95_ms", float("inf"))])
def test_non_numeric_negative_or_non_finite_sla_values_are_flagged(key, value):
    c = good_contract()
    c["sla"][key] = value
    assert any("sla." + key in p for p in lint_contract(c)), (key, value)


