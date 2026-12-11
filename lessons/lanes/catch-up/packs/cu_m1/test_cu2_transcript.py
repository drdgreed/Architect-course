"""CU-1.2 acceptance tests: reading a tool-use transcript. Offline."""
import json
import os

import pytest

from transcript import check_transcript, pair_calls, tool_uses

with open(os.path.join(os.environ["CU_DATA_DIR"], "transcripts.json")) as f:
    T = json.load(f)

OK = ["ok_single", "ok_parallel", "ok_error_then_recovery"]
BAD = ["bad_split_results", "bad_missing_result", "bad_text_before_result", "bad_wrong_id"]


@pytest.mark.parametrize("name", OK)
def test_well_formed_transcripts_have_no_problems(name):
    assert check_transcript(T[name]) == []


@pytest.mark.parametrize("name", BAD)
def test_each_bad_transcript_is_flagged(name):
    assert check_transcript(T[name])


def test_split_results_name_the_missing_id():
    problems = check_transcript(T["bad_split_results"])
    assert any("toolu_b" in p and "missing" in p for p in problems)


def test_missing_result_names_the_id():
    problems = check_transcript(T["bad_missing_result"])
    assert any("toolu_b" in p for p in problems)


def test_text_before_result_is_flagged_even_though_the_id_matches():
    problems = check_transcript(T["bad_text_before_result"])
    assert problems and not any("missing" in p for p in problems)


def test_wrong_id_is_reported_both_ways():
    problems = check_transcript(T["bad_wrong_id"])
    assert any("toolu_01" in p for p in problems) and any("toolu_99" in p for p in problems)


def test_tool_uses_only_reads_assistant_messages():
    assert tool_uses(T["ok_single"][0]) == []
    assert [u["id"] for u in tool_uses(T["ok_parallel"][1])] == ["toolu_a", "toolu_b"]
    assert tool_uses(T["ok_single"][-1]) == []


def test_tool_uses_ignores_text_blocks():
    assert len(tool_uses(T["ok_single"][1])) == 1


def test_pair_calls_in_call_order_with_error_flags():
    calls = pair_calls(T["ok_error_then_recovery"])
    assert [(c["name"], c["is_error"]) for c in calls] == [("orders_get", True), ("orders_get", False)]
    assert calls[0]["input"] == {"order_id": "10001"}
    assert "ORD-" in calls[0]["content"]


def test_pair_calls_matches_by_id_not_position():
    msgs = [dict(m) for m in T["ok_parallel"]]
    msgs[2] = {"role": "user", "content": list(reversed(T["ok_parallel"][2]["content"]))}
    calls = pair_calls(msgs)
    assert [c["input"]["order_id"] for c in calls] == ["ORD-10001", "ORD-10002"]
    assert calls[0]["content"] == '{"status":"delivered"}'


def test_pair_calls_raises_when_a_result_is_missing():
    with pytest.raises(ValueError):
        pair_calls(T["bad_missing_result"])


def test_a_transcript_ending_on_a_tool_use_is_flagged():
    msgs = T["ok_single"][:2]
    assert check_transcript(msgs)


# R2-lanes-a-27: a tool_use with no id is a problem, not a KeyError.
def test_a_tool_use_without_an_id_is_reported():
    msgs = [{"role": "user", "content": "hi"},
            {"role": "assistant", "content": [{"type": "tool_use", "name": "x", "input": {}}]},
            {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}]
    assert check_transcript(msgs) == ["message 1: a tool_use has no id"]
