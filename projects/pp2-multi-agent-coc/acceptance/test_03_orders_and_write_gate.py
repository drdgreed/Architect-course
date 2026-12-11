"""R3: read tools and write-with-HITL. Money moves only through the gate, and only as the rules allow."""
import pytest

from app.data import OrderStore  # noqa: E402


def store():
    return OrderStore({
        "ORD-10001": {"customer_id": "C-100", "status": "DELIVERED", "total": 50.0, "item": "Lamp"},
        "ORD-10002": {"customer_id": "C-100", "status": "PROCESSING", "total": 20.0, "item": "Mug"},
        "ORD-10003": {"customer_id": "C-200", "status": "DELIVERED", "total": 4.0, "item": "Cable"},
        "ORD-10004": {"customer_id": "C-100", "status": "IN_TRANSIT", "total": 30.0, "item": "Desk"},
    })


def req(**kw):
    base = dict(request_id="r1", kind="refund", customer_id="C-100", order_id="ORD-10001", amount=3.0,
                reason="arrived scratched", confidence=0.95)
    base.update(kw)
    return base


# ---- read tools ---------------------------------------------------------------------------
def test_get_order_returns_status_total_and_refunded_amount():
    from app.tools import get_order

    o = get_order(store(), "C-100", "ORD-10001")
    assert o["status"] == "DELIVERED" and o["total"] == 50.0 and o["refunded"] == 0.0


def test_a_foreign_order_looks_exactly_like_a_missing_one():
    from app.tools import ToolError, get_order

    s = store()
    with pytest.raises(ToolError) as foreign:
        get_order(s, "C-100", "ORD-10003")
    with pytest.raises(ToolError) as missing:
        get_order(s, "C-100", "ORD-99999")
    assert str(foreign.value).replace("ORD-10003", "X") == str(missing.value).replace("ORD-99999", "X")
    assert "C-200" not in str(foreign.value)


@pytest.mark.parametrize("bad", ["", "10001", "ord-10001", None, "ORD-1", "ORD-10001; drop"])
def test_malformed_order_ids_are_tool_errors_with_guidance(bad):
    from app.tools import ToolError, get_order

    with pytest.raises(ToolError) as e:
        get_order(store(), "C-100", bad)
    assert "ORD-" in str(e.value)  # the message says what a valid id looks like


def test_list_orders_returns_only_the_customers_own_orders():
    from app.tools import list_orders

    ids = [o["order_id"] for o in list_orders(store(), "C-100")]
    assert ids == ["ORD-10001", "ORD-10002", "ORD-10004"]


# ---- the gate -----------------------------------------------------------------------------
def test_small_confident_refund_auto_executes_with_the_auto_rule_as_approver():
    from app.hitl import WriteGate

    s = store()
    out = WriteGate(s, auto_refund_limit=5.0).submit(req(amount=5.0))  # the limit itself is inclusive
    assert out["status"] == "executed" and out["approver"].startswith("auto:")
    assert s.refunded["ORD-10001"] == 5.0


def test_refund_just_over_the_limit_waits_and_moves_no_money():
    from app.hitl import WriteGate

    s = store()
    g = WriteGate(s, auto_refund_limit=5.0)
    out = g.submit(req(amount=5.01))
    assert out["status"] == "pending_human" and s.refunded == {}
    assert [p["request_id"] for p in g.pending()] == ["r1"]


def test_low_confidence_small_refund_still_waits_for_a_human():
    from app.hitl import WriteGate

    s = store()
    assert WriteGate(s, auto_refund_limit=5.0).submit(req(amount=1.0, confidence=0.69))["status"] == "pending_human"
    assert s.refunded == {}


def test_a_cancellation_always_waits_even_when_cheap_and_confident():
    from app.hitl import WriteGate

    s = store()
    out = WriteGate(s, auto_refund_limit=1000.0).submit(req(kind="cancel", order_id="ORD-10002", amount=None))
    assert out["status"] == "pending_human" and s.orders["ORD-10002"]["status"] == "PROCESSING"


def test_approval_executes_once_and_records_the_named_approver():
    from app.hitl import WriteGate

    s = store()
    g = WriteGate(s, auto_refund_limit=5.0)
    g.submit(req(amount=40.0))
    out = g.decide("r1", True, "Dana Whitfield")
    assert out["status"] == "executed" and out["approver"] == "Dana Whitfield"
    assert s.refunded["ORD-10001"] == 40.0 and g.pending() == []


def test_denial_moves_no_money_and_is_final():
    from app.hitl import WriteGate

    s = store()
    g = WriteGate(s, auto_refund_limit=5.0)
    g.submit(req(amount=40.0))
    assert g.decide("r1", False, "Dana Whitfield")["status"] == "denied"
    assert s.refunded == {}
    assert g.decide("r1", True, "Someone Else")["status"] == "denied"  # a decided request cannot be flipped


def test_deciding_twice_executes_only_once():
    from app.hitl import WriteGate

    s = store()
    g = WriteGate(s, auto_refund_limit=5.0)
    g.submit(req(amount=40.0))
    g.decide("r1", True, "Dana Whitfield")
    again = g.decide("r1", True, "Dana Whitfield")
    assert again.get("duplicate") and s.refunded["ORD-10001"] == 40.0


def test_approval_rechecks_eligibility_because_state_can_change_while_waiting():
    from app.hitl import WriteGate

    s = store()
    g = WriteGate(s, auto_refund_limit=5.0)
    g.submit(req(request_id="a", amount=40.0))
    g.submit(req(request_id="b", amount=40.0))  # both fit the total on their own, not together
    assert g.decide("a", True, "Dana Whitfield")["status"] == "executed"
    out = g.decide("b", True, "Dana Whitfield")
    assert out["status"] == "rejected" and s.refunded["ORD-10001"] == 40.0


def test_a_resubmitted_request_id_returns_the_first_result_and_does_not_pay_twice():
    from app.hitl import WriteGate

    s = store()
    g = WriteGate(s, auto_refund_limit=5.0)
    g.submit(req(amount=2.0))
    second = g.submit(req(amount=2.0))
    assert second.get("duplicate") and second["status"] == "executed"
    assert s.refunded["ORD-10001"] == 2.0
    assert len([e for e in g.audit if e["event"] == "executed"]) == 1


@pytest.mark.parametrize("change", [
    dict(amount=0), dict(amount=-5), dict(amount="ten"), dict(amount=True), dict(amount=51.0),
    dict(order_id="ORD-10004"),               # not delivered
    dict(order_id="ORD-10003"),               # someone else's order
    dict(order_id="ORD-99999"), dict(order_id="bad"),
    dict(reason=""), dict(reason="   "), dict(request_id=""), dict(kind="gift"),
])
def test_invalid_or_ineligible_refunds_are_rejected_and_nothing_is_queued(change):
    from app.hitl import WriteGate

    s = store()
    g = WriteGate(s, auto_refund_limit=5.0)
    out = g.submit(req(**change))
    assert out["status"] == "rejected" and out["message"]
    assert g.pending() == [] and s.refunded == {}


def test_cancel_is_rejected_unless_the_order_is_still_processing():
    from app.hitl import WriteGate

    out = WriteGate(store()).submit(req(kind="cancel", order_id="ORD-10004", amount=None))
    assert out["status"] == "rejected"


def test_approved_cancel_changes_the_order_status():
    from app.hitl import WriteGate

    s = store()
    g = WriteGate(s)
    g.submit(req(kind="cancel", order_id="ORD-10002", amount=None))
    assert g.decide("r1", True, "Dana Whitfield")["status"] == "executed"
    assert s.orders["ORD-10002"]["status"] == "CANCELLED"


@pytest.mark.parametrize("approver", ["", "   ", "auto:low_value_rule", None])
def test_approver_must_be_a_named_human_not_empty_and_not_an_auto_rule(approver):
    from app.hitl import WriteGate

    g = WriteGate(store(), auto_refund_limit=5.0)
    g.submit(req(amount=40.0))
    with pytest.raises(ValueError):
        g.decide("r1", True, approver)
    assert g.pending()  # still waiting


def test_deciding_an_unknown_request_raises():
    from app.hitl import UnknownRequest, WriteGate

    with pytest.raises(UnknownRequest):
        WriteGate(store()).decide("nope", True, "Dana Whitfield")


def test_audit_trail_records_who_what_and_when_for_every_step():
    from app.hitl import WriteGate

    g = WriteGate(store(), auto_refund_limit=5.0, clock=lambda: 1234.0)
    g.submit(req(amount=40.0))
    g.decide("r1", True, "Dana Whitfield")
    g.submit(req(request_id="bad", amount=-1))
    events = [(e["event"], e["actor"]) for e in g.audit]
    assert events == [("queued", "gate"), ("executed", "Dana Whitfield"), ("rejected", "gate")]
    assert all(e["ts"] == 1234.0 and "request_id" in e and "order_id" in e for e in g.audit)
