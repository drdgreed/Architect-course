"""Regression tests for the code-review findings on M2.5 (R-M2M3A-18 to 25)."""
import json
import threading

import pytest

from coc_kb import make_registry
from connection_choice import select_connection
from contract_lint import derive_test_names
from hitl_gate import RefundGate
from mcp_config_lint import lint_mcp_json


def args(**kw):
    base = dict(request_id="r1", order_id="ORD-1001", amount=20.0, reason="damaged item", confidence=0.95)
    base.update(kw)
    return base


def human(ok=True, name="dana"):
    return lambda a: {"approved": ok, "approver": name}


# --- R-M2M3A-18 --------------------------------------------------------------------------------
@pytest.mark.parametrize("amount", [float("nan"), float("inf"), True, "50", 10.001, 10 ** 9])
def test_unorderable_or_odd_amounts_are_invalid_and_pay_nothing(amount):
    gate = RefundGate(limit=50.0, approver=human())
    out = gate.issue_refund(args(amount=amount))
    assert out["is_error"] is True and gate.paid == []


def test_nan_confidence_does_not_skip_review():
    gate = RefundGate(limit=50.0, approver=None)
    out = gate.issue_refund(args(confidence=float("nan")))
    assert out["is_error"] is True and gate.paid == []


@pytest.mark.parametrize("verdict", [{"approved": "false", "approver": "dana"}, {"approved": 1, "approver": "dana"},
                                     {"approved": True}, {"approved": True, "approver": ""}, "yes", None])
def test_only_a_true_verdict_with_a_named_approver_pays(verdict):
    gate = RefundGate(limit=50.0, approver=lambda a: verdict)
    out = gate.issue_refund(args(amount=500.0))
    assert out["status"] == "pending_human" and gate.paid == []


# --- R-M2M3A-19 --------------------------------------------------------------------------------
@pytest.mark.parametrize("oid", ["ORD-1\n", "ORD-١٢", "ORD-1 ", 5, ["ORD-1"]])
def test_order_id_must_be_ascii_digits_with_no_trailing_text(oid):
    gate = RefundGate(limit=50.0, approver=human())
    assert gate.issue_refund(args(order_id=oid))["is_error"] is True and gate.paid == []


# --- R-M2M3A-20 --------------------------------------------------------------------------------
def test_splitting_a_refund_cannot_evade_the_per_order_limit():
    gate = RefundGate(limit=50.0, approver=None)
    statuses = [gate.issue_refund(args(request_id="s%d" % i, order_id="ORD-9", amount=20.0))["status"]
                for i in range(4)]
    assert statuses[:2] == ["approved", "approved"] and statuses[2] == "pending_human"
    assert len(gate.paid) == 2


def test_a_refund_cannot_exceed_what_remains_on_the_order():
    gate = RefundGate(limit=500.0, approver=human(), order_values={"ORD-5": 100})
    assert gate.issue_refund(args(request_id="a", order_id="ORD-5", amount=80.0))["status"] == "approved"
    out = gate.issue_refund(args(request_id="b", order_id="ORD-5", amount=30.0))
    assert out["status"] == "denied" and len(gate.paid) == 1


# --- R-M2M3A-21 --------------------------------------------------------------------------------
def test_missing_confidence_goes_to_a_human():
    gate = RefundGate(limit=50.0, approver=None)
    a = args()
    del a["confidence"]
    assert gate.issue_refund(a)["status"] == "pending_human"


def test_replay_with_the_same_id_but_a_different_request_is_a_conflict():
    gate = RefundGate(limit=50.0, approver=None)
    gate.issue_refund(args())
    out = gate.issue_refund(args(order_id="ORD-2", amount=40.0))
    assert out["is_error"] is True and len(gate.paid) == 1


def test_a_pending_request_can_be_resolved_once_and_the_replay_sees_the_result():
    gate = RefundGate(limit=50.0, approver=None)
    gate.issue_refund(args(amount=200.0))
    assert gate.paid == []
    assert gate.resolve("r1", True, "dana")["status"] == "approved"
    assert gate.paid == [("ORD-1001", 200.0)]
    assert gate.issue_refund(args(amount=200.0))["status"] == "approved"
    assert gate.resolve("r1", True, "dana")["is_error"] is True  # cannot pay twice
    assert len(gate.paid) == 1


def test_unhashable_request_id_is_invalid_not_a_crash():
    gate = RefundGate(limit=50.0, approver=None)
    assert gate.issue_refund(args(request_id=["x"]))["is_error"] is True


def test_concurrent_calls_with_one_request_id_pay_once():
    gate = RefundGate(limit=50.0, approver=None)
    barrier = threading.Barrier(8)

    def go():
        barrier.wait()
        gate.issue_refund(args())
    ts = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(gate.paid) == 1


# --- R-M2M3A-22 --------------------------------------------------------------------------------
def _cfg(server):
    return json.dumps({"mcpServers": {"s": server}})


@pytest.mark.parametrize("server", [
    {"type": "stdio", "command": "x", "args": ["--token", "sk-abcdefghijklmnop"]},
    {"type": "stdio", "command": "x", "args": ["--api-key=plainvalue123"]},
    {"type": "http", "url": "https://x.example/mcp?api_key=sk-abcdefghijklmnop"},
    {"type": "http", "url": "https://x.example/mcp?token=plainvalue123"},
])
def test_literal_secrets_in_args_and_urls_are_flagged(server):
    assert any("literal secret" in p for p in lint_mcp_json(_cfg(server)))


def test_variable_expansion_in_args_and_urls_is_fine():
    ok = {"type": "stdio", "command": "x", "args": ["--token", "${COC_TOKEN}"]}
    assert lint_mcp_json(_cfg(ok)) == []
    assert lint_mcp_json(_cfg({"type": "http", "url": "https://x.example/mcp?token=${COC_TOKEN}"})) == []


@pytest.mark.parametrize("url", ["http://localhost.evil.com/mcp", "http://127.0.0.1.evil.com/mcp",
                                 "http://localhost@evil.com/mcp"])
def test_plain_http_only_to_the_real_loopback_host(url):
    assert any("https" in p for p in lint_mcp_json(_cfg({"type": "http", "url": url})))


def test_real_loopback_http_is_allowed():
    assert lint_mcp_json(_cfg({"type": "http", "url": "http://localhost:8080/mcp"})) == []


@pytest.mark.parametrize("text", ["[]", "null", '{"mcpServers": {"a": "x"}}', '"x"'])
def test_wrong_shapes_return_problems_not_exceptions(text):
    assert lint_mcp_json(text)


# --- R-M2M3A-23 --------------------------------------------------------------------------------
def test_derived_test_names_are_valid_identifiers_and_unique():
    c = {"output": {"guarantees": ["verdict is one of supported, unsupported, contradicted, unknown today",
                                   "verdict is one of supported, unsupported, contradicted, unknown tomorrow"]},
         "failure_modes": [{"type": "timeout / retry"}],
         "hitl_triggers": [{"condition": "amount > 50 USD"}]}
    names = derive_test_names(c)
    assert all(n.isidentifier() for n in names) and len(set(names)) == len(names)


# --- R-M2M3A-24 --------------------------------------------------------------------------------
def test_search_strips_the_query_and_bounds_its_length():
    handler = make_registry(gate=None)["tools"]["search_policy"]["handler"]
    assert handler({"query": " refunds "})["results"][0]["id"] == "refunds"
    assert handler({"query": "r"})["is_error"] is True
    assert handler({"query": "x" * 5000})["is_error"] is True


# --- R-M2M3A-25 --------------------------------------------------------------------------------
def _req(**kw):
    base = dict(peer_is_agent=False, shared_across_agents=False, has_direct_api_or_cli=True,
                latency_budget_ms=100, stateful=False, tool_count=3, untrusted_output=False)
    base.update(kw)
    return base


@pytest.mark.parametrize("bad", [dict(latency_budget_ms=None), dict(peer_is_agent="false"),
                                 dict(tool_count=float("nan")), dict(latency_budget_ms=True)])
def test_connection_choice_rejects_wrong_types(bad):
    with pytest.raises(ValueError):
        select_connection(_req(**bad))
