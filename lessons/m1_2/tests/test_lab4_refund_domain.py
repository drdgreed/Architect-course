"""Lab 4 acceptance tests: the three COC tools behind the definitions (read, compute, write-with-confirmation).

Contract: coc_tools/domain.py with ToolError(Exception) and
  orders_get(order_id, response_format="concise") -> str        (JSON text)
  refunds_check(order_id, reason) -> str                         (JSON text; read-only)
  refunds_issue(order_id, amount_usd, idempotency_key, confirmed) -> str
  reset() -> None                                                 (clears the refund ledger; tests call it)
The data is synthetic. Order IDs look like ORD-10001.
Also: coc_tools/sdk_server.py with ALLOWED_TOOLS (list of str) for the Agent SDK build (optional import test below).
"""
import json

import pytest

from coc_tools import domain
from coc_tools.domain import ToolError


@pytest.fixture(autouse=True)
def clean():
    domain.reset()


def test_concise_is_smaller_than_detailed_and_detailed_keeps_ids():
    concise = domain.orders_get("ORD-10001")
    detailed = domain.orders_get("ORD-10001", response_format="detailed")
    assert len(concise) < len(detailed)
    assert "ORD-10001" in detailed
    json.loads(concise)
    json.loads(detailed)


def test_unknown_order_error_teaches_the_format():
    with pytest.raises(ToolError) as e:
        domain.orders_get("12345")
    msg = str(e.value)
    assert "ORD-" in msg and "12345" in msg


def test_check_is_read_only_and_reports_eligibility():
    before = json.dumps(domain.LEDGER, sort_keys=True)
    out = json.loads(domain.refunds_check("ORD-10001", "arrived broken"))
    assert out["eligible"] is True
    assert out["amount_usd"] > 0
    assert json.dumps(domain.LEDGER, sort_keys=True) == before


def test_check_explains_ineligible_orders():
    out = json.loads(domain.refunds_check("ORD-10002", "changed my mind"))
    assert out["eligible"] is False
    assert out["reason"]


def test_issue_without_confirmation_is_refused_and_writes_nothing():
    with pytest.raises(ToolError):
        domain.refunds_issue("ORD-10001", 49.99, "key-1", confirmed=False)
    assert domain.LEDGER == {}


def test_issue_is_idempotent_for_the_same_key():
    first = json.loads(domain.refunds_issue("ORD-10001", 49.99, "key-1", confirmed=True))
    second = json.loads(domain.refunds_issue("ORD-10001", 49.99, "key-1", confirmed=True))
    assert first["refund_id"] == second["refund_id"]
    assert len(domain.LEDGER) == 1


def test_issue_refuses_an_amount_above_the_order_total_or_an_ineligible_order():
    with pytest.raises(ToolError):
        domain.refunds_issue("ORD-10001", 5000.0, "key-2", confirmed=True)
    with pytest.raises(ToolError):
        domain.refunds_issue("ORD-10002", 10.0, "key-3", confirmed=True)
    assert domain.LEDGER == {}


def test_agent_sdk_server_pre_approves_reads_only():
    pytest.importorskip("claude_agent_sdk")
    from coc_tools.sdk_server import ALLOWED_TOOLS
    assert all(t.startswith("mcp__coc__") for t in ALLOWED_TOOLS)
    assert "mcp__coc__orders_get" in ALLOWED_TOOLS
    assert "mcp__coc__refunds_issue" not in ALLOWED_TOOLS


# --- review fixes: limits belong to the order, idempotency keys belong to one request, money is validated ---

def issue(order, amount, key, confirmed=True):
    return json.loads(domain.refunds_issue(order, amount, key, confirmed))


def test_a_new_key_cannot_refund_the_same_order_twice():
    # R-M01-09: models regenerate keys on retry. The cap is per order, not per call.
    issue("ORD-10001", 49.99, "k1")
    with pytest.raises(ToolError):
        issue("ORD-10001", 49.99, "k2")
    assert len(domain.LEDGER) == 1


def test_partial_refunds_add_up_to_the_total_and_no_further():
    issue("ORD-10001", 20.00, "a")
    issue("ORD-10001", 29.99, "b")
    with pytest.raises(ToolError):
        issue("ORD-10001", 0.01, "c")
    assert json.loads(domain.refunds_check("ORD-10001", "x"))["eligible"] is False


def test_check_reports_what_is_left_to_refund():
    issue("ORD-10001", 20.00, "a")
    assert json.loads(domain.refunds_check("ORD-10001", "x"))["amount_usd"] == 29.99


def test_a_reused_key_with_different_parameters_is_a_conflict_not_a_replay():
    issue("ORD-10001", 10.00, "k1")
    with pytest.raises(ToolError) as e:
        issue("ORD-10001", 5.00, "k1")
    assert "different request" in str(e.value)
    with pytest.raises(ToolError):
        issue("ORD-10002", 10.00, "k1")


@pytest.mark.parametrize("amount", [-20.0, 0, 0.0, float("nan"), float("inf"), "5", True, None, 10.005, 1e9])
def test_amounts_that_are_not_real_money_are_refused(amount):
    with pytest.raises(ToolError):
        domain.refunds_issue("ORD-10001", amount, "k", True)
    assert domain.LEDGER == {}


@pytest.mark.parametrize("confirmed", ["false", "no", 1, "true", None, [], 0])
def test_confirmed_must_be_the_real_true(confirmed):
    # R-M01-11: the string "false" is truthy. Only True counts.
    with pytest.raises(ToolError):
        domain.refunds_issue("ORD-10001", 1.0, "k", confirmed)
    assert domain.LEDGER == {}


def test_concurrent_requests_cannot_overspend_one_order():
    import threading
    results = []

    def worker(i):
        try:
            issue("ORD-10001", 49.99, "key-%d" % i)
            results.append("ok")
        except ToolError:
            results.append("refused")

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert results.count("ok") == 1 and len(domain.LEDGER) == 1


def test_the_write_tool_marks_itself_so_no_registry_can_forget_the_guard():
    from coc_tools.approval import write_tools
    from coc_tools.cli import build_registry
    assert write_tools(build_registry()) == {"refunds_issue"}


def test_wrap_turns_any_exception_into_an_error_result_without_the_sdk():
    import asyncio
    from coc_tools.sdk_wrap import wrap

    def tool_error(**kw):
        raise ToolError("Order 'x' not found. Order IDs look like ORD-10001.")

    def boom(**kw):
        raise RuntimeError("secret path /etc/hidden")

    r1 = asyncio.run(wrap(tool_error)({}))
    r2 = asyncio.run(wrap(boom)({}))
    assert r1["is_error"] and "ORD-10001" in r1["content"][0]["text"]
    assert r2["is_error"] and "/etc/hidden" not in r2["content"][0]["text"]
