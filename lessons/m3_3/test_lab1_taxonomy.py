# Acceptance tests for M3.3 Lab 1: mapping incidents to the failure taxonomy.
from taxonomy import CONTROL, classify, prescribe


def call(name, args="x", result="ok", write=False, error=""):
    return {"type": "tool_call", "name": name, "args": args, "result": result, "write": write, "error": error}


def test_repeated_identical_calls_are_a_loop():
    assert "loop" in classify([call("search")] * 3)
    assert "loop" not in classify([call("search"), call("search"), call("lookup"), call("search")])


def test_alternating_pair_is_oscillation_not_loop():
    seq = [call("a"), call("b")] * 3
    found = classify(seq)
    assert "oscillation" in found and "loop" not in found


def test_timeout_and_plain_failure_are_different_classes():
    assert classify([call("db", result="timeout")]) == {"tool_timeout"}
    assert classify([call("db", result="error", error="503")]) == {"tool_failure"}


def test_invalid_arguments_are_their_own_class():
    assert classify([call("refund", result="error", error="invalid_argument: amount")]) == {"bad_args"}


def test_some_writes_landing_and_one_failing_is_partial_failure():
    seq = [call("charge", write=True), call("ship", write=True, result="error", error="500")]
    assert classify(seq) == {"tool_failure", "partial_failure"}


def test_every_class_has_a_prescribed_control():
    assert set(CONTROL) == {"loop", "oscillation", "tool_timeout", "tool_failure", "bad_args", "partial_failure"}
    assert list(prescribe({"loop", "bad_args"})) == ["bad_args", "loop"]
