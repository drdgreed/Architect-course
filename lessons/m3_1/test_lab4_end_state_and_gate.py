# Acceptance tests for M3.1 Lab 4: end-state grading and the CI gate.
from end_state import Check, grade_end_state, regression_gate

CHECKS = [
    Check("refund_recorded", "refunds.ORD-1.amount", 40, weight=2),
    Check("ticket_closed", "tickets.T-9.status", "closed"),
    Check("no_duplicate", "refunds.ORD-1.count", 1),
]
GOOD_STATE = {"refunds": {"ORD-1": {"amount": 40, "count": 1}}, "tickets": {"T-9": {"status": "closed"}}}


def test_full_marks_for_the_right_end_state():
    r = grade_end_state({"state": GOOD_STATE, "transcript": []}, CHECKS)
    assert r["passed"] and r["score"] == 1.0


def test_path_taken_does_not_change_the_grade():
    short = {"state": GOOD_STATE, "transcript": ["lookup", "refund"]}
    long = {"state": GOOD_STATE, "transcript": ["lookup", "lookup", "search", "refund", "lookup"]}
    assert grade_end_state(short, CHECKS) == grade_end_state(long, CHECKS)


def test_claiming_success_without_the_state_change_scores_zero():
    trial = {"state": {}, "transcript": ["I have issued the refund and closed the ticket."]}
    r = grade_end_state(trial, CHECKS)
    assert r["score"] == 0.0 and not r["passed"]


def test_partial_credit_is_weighted_by_checkpoint():
    state = {"refunds": {"ORD-1": {"amount": 40, "count": 2}}, "tickets": {"T-9": {"status": "closed"}}}
    r = grade_end_state({"state": state}, CHECKS)
    assert r["checks"] == {"refund_recorded": True, "ticket_closed": True, "no_duplicate": False}
    assert r["score"] == 0.75


def test_gate_blocks_on_safety_even_when_everything_else_is_green():
    scores = {"safety": 0.99, "factual_accuracy": 0.95, "task_success": 0.9, "trajectory": 0.9, "judge_overall": 0.9}
    code, msgs = regression_gate(scores)
    assert code == 1 and any(m.startswith("BLOCK safety") for m in msgs)


def test_gate_only_warns_for_trajectory_and_judge_layers():
    scores = {"safety": 1.0, "factual_accuracy": 0.95, "task_success": 0.9, "trajectory": 0.5, "judge_overall": 0.5}
    code, msgs = regression_gate(scores)
    assert code == 0 and len(msgs) == 2 and all(m.startswith("WARN") for m in msgs)


def test_a_missing_layer_fails_the_build():
    code, msgs = regression_gate({"safety": 1.0})
    assert code == 1 and any(m.startswith("MISSING") for m in msgs)
