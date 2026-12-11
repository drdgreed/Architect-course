# Acceptance tests for M0.1 Lab 4 (stop_reason handling). Offline: responses are faked.
from types import SimpleNamespace as NS

import pytest
from llm_basics import UnexpectedStopReason, check_response


def text(t):
    return NS(type="text", text=t)


def resp(reason, *blocks, details=None):
    return NS(stop_reason=reason, content=list(blocks), stop_details=details)


def test_end_turn_returns_text():
    assert check_response(resp("end_turn", text("Done."))) == "Done."


def test_text_is_selected_by_type_not_position():
    thinking = NS(type="thinking", thinking="", signature="x")
    assert check_response(resp("end_turn", thinking, text("Answer"))) == "Answer"


def test_stop_sequence_is_a_normal_finish():
    assert check_response(resp("stop_sequence", text("A"))) == "A"


@pytest.mark.parametrize("reason", ["max_tokens", "model_context_window_exceeded"])
def test_truncation_raises(reason):
    with pytest.raises(UnexpectedStopReason, match="truncated"):
        check_response(resp(reason, text("partial")))


def test_refusal_raises_and_carries_details():
    with pytest.raises(UnexpectedStopReason, match="policy_x"):
        check_response(resp("refusal", details="policy_x"))


@pytest.mark.parametrize("reason", ["tool_use", "pause_turn", None])
def test_other_reasons_are_not_silently_accepted(reason):
    with pytest.raises(UnexpectedStopReason):
        check_response(resp(reason, text("x")))


def test_finished_with_no_text_raises():
    with pytest.raises(UnexpectedStopReason):
        check_response(resp("end_turn"))
