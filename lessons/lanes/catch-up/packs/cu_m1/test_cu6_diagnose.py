"""CU-1.6 acceptance tests: sorting failed traces by layer. Offline."""
import json
import os

import pytest

from diagnose import classify_failure, tally

with open(os.path.join(os.environ["CU_DATA_DIR"], "traces.json")) as f:
    TRACES = {t["id"]: t for t in json.load(f)}


@pytest.mark.parametrize("tid,expected", [
    ("t1", "ok"),
    ("t2", "retrieval_failure"),
    ("t3", "prompt_failure"),
    ("t4", "tool_failure"),
    ("t5", "model_refusal"),
    ("t6", "truncated"),
    ("t7", "prompt_failure"),
    ("t8", "retrieval_partial"),
    ("t9", "ok"),
])
def test_each_trace_lands_in_its_layer(tid, expected):
    assert classify_failure(TRACES[tid]) == expected


def test_a_good_answer_is_ok_even_when_a_tool_errored_on_the_way():
    rec = dict(TRACES["t1"], tool_errors=["Malformed order id"])
    assert classify_failure(rec) == "ok"


def test_stop_reason_is_checked_before_retrieval():
    rec = dict(TRACES["t2"], stop_reason="max_tokens")
    assert classify_failure(rec) == "truncated"


def test_tool_failure_is_checked_before_retrieval():
    rec = dict(TRACES["t2"], tool_errors=["timeout"])
    assert classify_failure(rec) == "tool_failure"


def test_unanswerable_question_that_got_an_answer_is_a_prompt_failure_not_retrieval():
    assert TRACES["t7"]["expected_ids"] == []
    assert classify_failure(TRACES["t7"]) == "prompt_failure"


def test_tally():
    assert tally(TRACES.values()) == {"ok": 2, "retrieval_failure": 1, "prompt_failure": 2,
                                      "tool_failure": 1, "model_refusal": 1, "truncated": 1,
                                      "retrieval_partial": 1}
