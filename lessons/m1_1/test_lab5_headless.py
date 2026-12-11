# Acceptance tests for M1.1 Lab 5: reading the JSON that `claude -p --output-format json --json-schema ...` prints.
import json

import pytest
from headless import HeadlessResultError, parse_headless_result

GOOD = json.dumps({"type": "result", "result": "ok", "session_id": "s1", "total_cost_usd": 0.0123,
                   "structured_output": {"category": "REFUND_ELIGIBLE", "reason": "Rule 1"}})


def test_structured_output_and_cost_are_returned():
    out, cost = parse_headless_result(GOOD)
    assert out["category"] == "REFUND_ELIGIBLE" and cost == pytest.approx(0.0123)


def test_cost_is_optional():
    data = json.loads(GOOD)
    del data["total_cost_usd"]
    assert parse_headless_result(json.dumps(data))[1] is None


def test_missing_structured_output_is_an_error_not_a_default():
    data = json.loads(GOOD)
    del data["structured_output"]
    with pytest.raises(HeadlessResultError):
        parse_headless_result(json.dumps(data))


@pytest.mark.parametrize("text", ["not json", "[]", json.dumps({"structured_output": "text"})])
def test_malformed_results_are_rejected(text):
    with pytest.raises(HeadlessResultError):
        parse_headless_result(text)


@pytest.mark.parametrize("cost", ['"abc"', "true", "NaN", "-1", "Infinity", "[1]"])
def test_a_bad_cost_raises_the_modules_own_error(cost):  # R2-lessons-m0-m1-12
    with pytest.raises(HeadlessResultError):
        parse_headless_result('{"structured_output": {"a": 1}, "total_cost_usd": %s}' % cost)


def test_a_non_string_input_raises_the_modules_own_error():
    with pytest.raises(HeadlessResultError):
        parse_headless_result(None)
