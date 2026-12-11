# Acceptance tests for M3.3 Lab 4: handling Managed Agents session statuses without a live session.
import pytest

from session_watch import budget_amount, decide, new_cap_is_valid, runtime_estimate_usd


def test_running_and_short_rescheduling_both_wait():
    assert decide("running") == "wait"
    assert decide("rescheduling", rescheduling_s=10) == "wait"


def test_stuck_rescheduling_escalates_to_a_human():
    assert decide("rescheduling", rescheduling_s=900) == "escalate"


def test_idle_alone_does_not_mean_done():
    assert decide("idle", work_done=False) == "send_follow_up_or_check_runs"
    assert decide("idle", work_done=True) == "collect_outputs_then_delete"


def test_budget_pause_is_a_human_decision_not_an_automatic_raise():
    assert decide("idle", stop_reason="budget_reached") == "escalate_budget"


def test_a_session_waiting_on_a_tool_confirmation_needs_an_answer_not_a_new_message():
    assert decide("idle", stop_reason="requires_action") == "answer_blocking_tool_calls"
    assert decide("idle", stop_reason="end_turn", work_done=True) == "collect_outputs_then_delete"


def test_terminated_is_a_failure():
    assert decide("terminated") == "fail_and_escalate"


def test_unknown_status_is_an_error_not_a_guess():
    with pytest.raises(ValueError):
        decide("sleeping")


def test_budget_is_whole_cents_as_a_string():
    assert budget_amount(1.25) == "125"
    assert budget_amount(1.0) == "100"
    with pytest.raises(ValueError):
        budget_amount(0)


def test_replacement_cap_must_exceed_consumption():
    assert new_cap_is_valid(200, 125) is True
    assert new_cap_is_valid(125, 125) is False


def test_runtime_estimate_matches_the_documented_worked_example():
    # Docs example: a 1-hour session with 50K input and 15K output tokens costs $0.58 in total,
    # of which $0.08 is session runtime, so tokens are $0.50.
    assert runtime_estimate_usd(1.0, 0.50) == pytest.approx(0.58)
    assert runtime_estimate_usd(0.0, 0.50) == pytest.approx(0.50)
