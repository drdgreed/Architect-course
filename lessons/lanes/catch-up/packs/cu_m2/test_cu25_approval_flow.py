"""CU-2.5 acceptance tests: an approval gate as a state."""
import pytest

from approval_flow import ApprovalFlow, IllegalTransition


def test_a_small_amount_is_approved_automatically_and_can_be_paid():
    f = ApprovalFlow(limit=50)
    assert f.propose("r1", "ORD-1", 20) == "approved"
    assert f.execute("r1") == "paid" and f.paid == [("ORD-1", 20)]
    assert f.log[0][3] == "auto"


def test_a_large_amount_waits_for_a_person_and_cannot_be_paid():
    f = ApprovalFlow(limit=50)
    assert f.propose("r1", "ORD-1", 200) == "pending_human"
    with pytest.raises(IllegalTransition):
        f.execute("r1")
    assert f.paid == []


def test_an_approval_by_a_named_person_lets_the_payment_through():
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 200)
    assert f.decide("r1", True, "dana.manager") == "approved"
    f.execute("r1")
    assert f.paid == [("ORD-1", 200)]
    assert ("r1", "pending_human", "approved", "dana.manager") in f.log


def test_a_denial_is_final_and_pays_nothing():
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 200)
    assert f.decide("r1", False, "dana.manager") == "denied"
    with pytest.raises(IllegalTransition):
        f.execute("r1")
    with pytest.raises(IllegalTransition):
        f.decide("r1", True, "someone.else")
    assert f.paid == []


def test_a_decision_needs_a_named_approver():
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 200)
    for who in ("", "   ", None):
        with pytest.raises(ValueError):
            f.decide("r1", True, who)
    assert f.status("r1") == "pending_human"


def test_an_auto_approved_request_cannot_be_decided_again():
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 20)
    with pytest.raises(IllegalTransition):
        f.decide("r1", False, "dana.manager")


def test_paying_twice_pays_once():
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 20)
    f.execute("r1")
    assert f.execute("r1") == "paid"
    assert len(f.paid) == 1


def test_proposing_the_same_request_id_again_changes_nothing():
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 200)
    f.decide("r1", True, "dana.manager")
    assert f.propose("r1", "ORD-1", 200) == "approved"  # the same request again changes nothing
    f.execute("r1")
    assert f.paid == [("ORD-1", 200)]


# R2-lanes-a-05: the same id with other parameters is a conflict, as with the idempotency key in CU-3.2.
def test_reusing_a_request_id_with_different_parameters_is_a_conflict():
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 20)
    with pytest.raises(ValueError):
        f.propose("r1", "ORD-1", 900)
    with pytest.raises(ValueError):
        f.propose("r1", "ORD-2", 20)
    assert f.status("r1") == "approved" and f.paid == []


# R2-lanes-a-04: approved must be a real bool; names compare without case or stray spaces; approvers is a list.
@pytest.mark.parametrize("value", ["false", "no", 0, 1, None])
def test_decide_rejects_a_non_bool_verdict(value):
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 200)
    with pytest.raises(ValueError):
        f.decide("r1", value, "dana.manager")
    assert f.status("r1") == "pending_human"


@pytest.mark.parametrize("who", ["ALICE", "alice ", " Alice"])
def test_self_approval_is_caught_whatever_the_case_or_spacing(who):
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 200, proposer="alice")
    with pytest.raises(PermissionError):
        f.decide("r1", True, who)


def test_an_approvers_string_is_refused_and_names_match_without_case():
    with pytest.raises(TypeError):
        ApprovalFlow(10, approvers="alice")
    f = ApprovalFlow(10, approvers=["Dana.Manager"])
    f.propose("r1", "ORD-1", 200)
    assert f.decide("r1", True, "dana.manager ") == "approved"


@pytest.mark.parametrize("amount", [0, -5, "ten"])
def test_a_bad_amount_is_rejected(amount):
    with pytest.raises(ValueError):
        ApprovalFlow(limit=50).propose("r1", "ORD-1", amount)


def test_the_limit_itself_is_automatic():
    assert ApprovalFlow(limit=50).propose("r1", "ORD-1", 50) == "approved"
    assert ApprovalFlow(limit=50).propose("r1", "ORD-1", 50.01) == "pending_human"


def test_an_unknown_request_is_a_key_error():
    with pytest.raises(KeyError):
        ApprovalFlow(limit=50).status("nope")


# R-LA-11, R-LA-27: who may approve, non-finite amounts, cumulative auto-approval per order.
def test_the_proposer_cannot_approve_their_own_request():
    f = ApprovalFlow(limit=50)
    f.propose("r1", "ORD-1", 200, proposer="claude-agent")
    with pytest.raises(PermissionError):
        f.decide("r1", True, "claude-agent")
    assert f.status("r1") == "pending_human"


def test_only_named_approvers_can_decide_when_a_list_is_given():
    f = ApprovalFlow(limit=50, approvers={"dana.manager"})
    f.propose("r1", "ORD-1", 200)
    with pytest.raises(PermissionError):
        f.decide("r1", True, "someone.else")
    assert f.decide("r1", True, "dana.manager") == "approved"


@pytest.mark.parametrize("amount", [float("nan"), float("inf"), True, "10", None])
def test_non_finite_or_non_numeric_amounts_are_refused(amount):
    f = ApprovalFlow(limit=50)
    with pytest.raises(ValueError):
        f.propose("r1", "ORD-1", amount)


def test_small_refunds_on_one_order_add_up_past_the_limit():
    f = ApprovalFlow(limit=50)
    assert f.propose("r1", "ORD-1", 30) == "approved"
    assert f.propose("r2", "ORD-1", 30) == "pending_human"  # 60 on one order is over the limit
    assert f.propose("r3", "ORD-2", 30) == "approved"       # a different order has its own total


def test_a_nan_limit_is_refused():
    with pytest.raises(ValueError):
        ApprovalFlow(limit=float("nan"))
