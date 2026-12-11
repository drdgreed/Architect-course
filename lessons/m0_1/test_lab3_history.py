# Acceptance tests for M0.1 Lab 3 (statelessness).
import pytest
from llm_basics import build_messages


def test_new_turn_is_last_and_is_user():
    msgs = build_messages([], "What is my name?")
    assert msgs == [{"role": "user", "content": "What is my name?"}]


def test_history_is_included_in_order():
    hist = [
        {"role": "user", "content": "My name is Alex."},
        {"role": "assistant", "content": "Nice to meet you, Alex."},
    ]
    msgs = build_messages(hist, "What is my name?")
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]
    assert msgs[0]["content"] == "My name is Alex."


def test_input_history_is_not_mutated():
    hist = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    before = [dict(m) for m in hist]
    build_messages(hist, "again")
    assert hist == before


def test_empty_user_text_rejected():
    with pytest.raises(ValueError):
        build_messages([], "   ")


def test_changing_the_result_never_changes_the_callers_history():  # R2-lessons-m0-m1-13
    hist = [{"role": "assistant", "content": [{"type": "text", "text": "hello"}]}]
    msgs = build_messages(hist, "again")
    msgs[0]["content"].append({"type": "text", "text": "extra"})
    assert len(hist[0]["content"]) == 1
