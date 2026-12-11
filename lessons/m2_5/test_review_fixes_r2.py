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
@pytest.mark.parametrize("bad", [0, "junk", -5, True, None, float("nan"), float("inf"), 0.001])
def test_an_unreadable_order_cap_is_a_constructor_error(bad):
    with pytest.raises(ValueError):
        RefundGate(limit=50, order_values={"ORD-1": bad})


def test_a_bad_order_id_in_the_map_is_a_constructor_error():
    with pytest.raises(ValueError):
        RefundGate(limit=50, order_values={"not-an-order": 100})


def test_an_order_missing_from_a_supplied_map_is_not_unlimited():
    gate = RefundGate(limit=50, order_values={"ORD-1": 100})
    out = gate.issue_refund(args(order_id="ORD-9"))
    assert out["status"] != "approved" and gate.paid == []


def test_an_unknown_order_cannot_be_approved_by_a_human_either():
    gate = RefundGate(limit=50, order_values={"ORD-1": 100}, approver=lambda a: {"approved": True, "approver": "dana"})
    assert gate.issue_refund(args(order_id="ORD-9", amount=500.0))["status"] != "approved"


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


def test_the_reference_contracts_name_the_field_their_guarantees_talk_about():
    import glob
    import os
    here = os.path.join(os.environ.get("LAB_DIR", "."), "contracts", "*.json")
    for path in glob.glob(here):
        c = json.load(open(path))
        if "verdict" in " ".join(c["output"]["guarantees"] + [h["condition"] for h in c["hitl_triggers"]]):
            assert "verdict" in c["output"]["schema"], path
        assert "result" not in c["output"]["schema"], path
