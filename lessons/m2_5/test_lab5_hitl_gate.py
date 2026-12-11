# lessons/m2_5/test_lab5_hitl_gate.py: learners run these, they do not write them.
import pytest

from coc_kb import make_registry
from hitl_gate import RefundGate, classify_action


def args(**kw):
    base = dict(request_id="r1", order_id="ORD-1001", amount=20.0, reason="damaged item", confidence=0.95)
    base.update(kw)
    return base


def test_small_confident_refund_runs_without_a_human_and_is_audited():
    gate = RefundGate(limit=50.0, approver=None)
    out = gate.issue_refund(args())
    assert out["status"] == "approved" and out["approver"] == "auto"
    assert len(gate.audit) == 1 and gate.audit[0]["amount"] == 20.0


def test_large_refund_with_no_approver_waits_and_moves_no_money():
    gate = RefundGate(limit=50.0, approver=None)
    out = gate.issue_refund(args(amount=200.0))
    assert out["status"] == "pending_human"
    assert gate.paid == []


def test_low_confidence_triggers_review_even_for_a_small_amount():
    gate = RefundGate(limit=50.0, approver=None)
    assert gate.issue_refund(args(confidence=0.4))["status"] == "pending_human"


def test_human_approval_pays_once_and_records_the_approver():
    gate = RefundGate(limit=50.0, approver=lambda a: {"approved": True, "approver": "dana"})
    out = gate.issue_refund(args(amount=200.0))
    assert out["status"] == "approved" and out["approver"] == "dana"
    assert gate.paid == [("ORD-1001", 200.0)]


def test_human_denial_pays_nothing():
    gate = RefundGate(limit=50.0, approver=lambda a: {"approved": False, "approver": "dana"})
    assert gate.issue_refund(args(amount=200.0))["status"] == "denied"
    assert gate.paid == []


def test_approver_that_raises_fails_closed():
    def boom(a):
        raise RuntimeError("queue down")
    gate = RefundGate(limit=50.0, approver=boom)
    assert gate.issue_refund(args(amount=200.0))["status"] == "pending_human"
    assert gate.paid == []


def test_same_request_id_never_pays_twice():
    gate = RefundGate(limit=50.0, approver=None)
    gate.issue_refund(args())
    again = gate.issue_refund(args())
    assert again["status"] == "approved" and again.get("duplicate") is True
    assert len(gate.paid) == 1


@pytest.mark.parametrize("bad", [dict(amount=0), dict(amount=-5), dict(order_id="bad"), dict(reason="")])
def test_invalid_requests_are_errors_not_payments(bad):
    gate = RefundGate(limit=50.0, approver=lambda a: {"approved": True, "approver": "x"})
    out = gate.issue_refund(args(**bad))
    assert out["is_error"] is True and gate.paid == []


def test_every_audit_entry_has_the_required_fields():
    gate = RefundGate(limit=50.0, approver=lambda a: {"approved": True, "approver": "dana"})
    gate.issue_refund(args(amount=200.0))
    for field in ("timestamp", "request_id", "order_id", "amount", "decision", "approver", "reason"):
        assert field in gate.audit[0]


def test_the_write_tool_is_registered_only_with_a_gate_and_marked_as_write():
    gate = RefundGate(limit=50.0, approver=None)
    tool = make_registry(gate=gate)["tools"]["issue_refund"]
    assert tool["write"] is True
    assert "human approver" in tool["description"]


@pytest.mark.parametrize("reversible,stakes,expected", [
    (True, "low", "auto"), (True, "high", "approve"),
    (False, "low", "approve"), (False, "high", "approve"),
    (False, "prohibited", "prohibit"),
])
def test_classify_action_by_reversibility_and_stakes(reversible, stakes, expected):
    assert classify_action(reversible, stakes) == expected
