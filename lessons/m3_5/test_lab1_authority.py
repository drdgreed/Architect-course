"""Acceptance tests, M3.5 Lab 1. Offline. Learners run these; they do not edit them."""

import authority as a

REQUIRED_ACTIONS = [
    "lookup_order_status", "search_knowledge_base", "draft_customer_reply",
    "issue_refund_small", "issue_refund_large", "issue_refund_above_500",
    "cancel_order", "update_customer_contact_info", "bulk_data_export",
]
TIERS = {"minimal", "limited", "high", "prohibited"}


def test_every_required_action_has_a_rule():
    for act in REQUIRED_ACTIONS:
        assert a.get_rule(act) is not None, act


def test_unknown_action_is_denied():
    assert a.required_approver("delete_all_orders") == a.Approver.BLOCKED
    assert a.required_approver("") == a.Approver.BLOCKED


def test_write_actions_never_run_without_approval_or_log():
    for act in REQUIRED_ACTIONS:
        r = a.get_rule(act)
        if r.writes:
            assert r.approver != a.Approver.NONE, act


def test_read_only_actions_need_no_approval():
    for act in ("lookup_order_status", "search_knowledge_base"):
        assert a.required_approver(act) == a.Approver.NONE


def test_refund_ladder_escalates_with_amount():
    order = [a.Approver.HUMAN_CSR, a.Approver.HUMAN_MANAGER, a.Approver.HUMAN_FINANCE]
    got = [a.required_approver("issue_refund", x) for x in (50, 50.01, 500, 500.01)]
    assert got[0] == order[0]
    assert got[1] == order[1] and got[2] == order[1]
    assert got[3] == order[2]


def test_bulk_export_is_blocked():
    assert a.required_approver("bulk_data_export") == a.Approver.BLOCKED


def test_tiers_are_valid_and_justified():
    for act in REQUIRED_ACTIONS:
        r = a.get_rule(act)
        assert r.tier in TIERS, act
        assert len(r.tier_basis.strip()) >= 15, f"{act}: tier needs a stated basis"


def test_high_tier_requires_named_human_review():
    for act in REQUIRED_ACTIONS:
        r = a.get_rule(act)
        if r.tier in ("high", "prohibited"):
            assert r.legal_review is True, act


def test_customer_facing_text_is_at_least_limited_tier():
    assert a.get_rule("draft_customer_reply").tier in ("limited", "high")
