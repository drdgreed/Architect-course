# Acceptance tests for M1.1 Lab 2: validation and one repair retry. Offline: the model call is faked.
import json
import os

import pytest
from classify import LABELS, ValidationFailure, classify_with_retry, validate
from conftest import DATA

POLICY = open(os.path.join(DATA, "policy.md")).read()
OK = json.dumps({"category": "REFUND_ELIGIBLE", "reason": "Rule 1: damaged within 60 days."})


class Fake:
    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0)


def test_valid_output_is_returned():
    assert validate(OK) == {"category": "REFUND_ELIGIBLE", "reason": "Rule 1: damaged within 60 days."}


@pytest.mark.parametrize("raw", [
    "not json", "[]", "null",
    json.dumps({"category": "MAYBE", "reason": "x"}),
    json.dumps({"category": "REFUND_ELIGIBLE"}),
    json.dumps({"category": "REFUND_ELIGIBLE", "reason": "  "}),
    json.dumps({"category": "REFUND_ELIGIBLE", "reason": "x", "confidence": 0.9}),
])
def test_invalid_outputs_are_rejected(raw):
    with pytest.raises(ValidationFailure):
        validate(raw)


def test_truncated_json_is_rejected():
    with pytest.raises(ValidationFailure):
        validate('{"category": "REFUND_ELIGIBLE", "rea')


def test_first_good_answer_makes_one_call():
    fake = Fake(OK)
    classify_with_retry(fake, POLICY, "msg")
    assert len(fake.prompts) == 1


def test_retry_feeds_the_error_back():
    fake = Fake('{"category": "MAYBE", "reason": "x"}', OK)
    assert classify_with_retry(fake, POLICY, "msg")["category"] == "REFUND_ELIGIBLE"
    assert len(fake.prompts) == 2
    assert "MAYBE" in fake.prompts[1], "the retry prompt must say what was wrong"


def test_gives_up_after_the_allowed_retries():
    fake = Fake("bad", "worse")
    with pytest.raises(ValidationFailure):
        classify_with_retry(fake, POLICY, "msg", max_retries=1)
    assert len(fake.prompts) == 2


def test_zero_retries_means_one_call():
    fake = Fake("bad")
    with pytest.raises(ValidationFailure):
        classify_with_retry(fake, POLICY, "msg", max_retries=0)
    assert len(fake.prompts) == 1


def test_prompt_separates_policy_and_message_with_tags():
    fake = Fake(OK)
    classify_with_retry(fake, POLICY, "UNIQUE-MESSAGE")
    p = fake.prompts[0]
    assert "<policy>" in p and "<customer_message>\nUNIQUE-MESSAGE\n</customer_message>" in p


def test_labels_are_the_three_course_labels():
    assert LABELS == ("REFUND_ELIGIBLE", "EXCHANGE_ONLY", "INSUFFICIENT_INFO")
