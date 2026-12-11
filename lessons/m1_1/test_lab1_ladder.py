# Acceptance tests for M1.1 Lab 1: the STRUCTURE of each prompt rung. Offline: no model is called.
import json
import os
import re

from conftest import DATA
from ladder import RUNGS

POLICY = open(os.path.join(DATA, "policy.md")).read()
MSG = "The blender arrived cracked. Delivered 3 days ago."
DATASET = [json.loads(line) for line in open(os.path.join(DATA, "returns_30.jsonl"))]


def build(name):
    return RUNGS[name](POLICY, MSG)


def test_five_rungs_in_order():
    assert list(RUNGS) == ["r1_bare", "r2_role", "r3_delimited", "r4_examples", "r5_reasoned"]


def test_every_rung_returns_system_and_user():
    for name in RUNGS:
        r = build(name)
        assert set(r) == {"system", "user"} and r["user"].strip()


def test_rung1_is_bare():
    r = build("r1_bare")
    assert r["system"] is None and "<" not in r["user"]


def test_rung2_sets_a_role_in_the_system_prompt():
    assert build("r2_role")["system"].startswith("You are")


def test_rung3_separates_data_from_instructions():
    u = build("r3_delimited")["user"]
    assert "<policy>" in u and "</policy>" in u and "<customer_message>" in u
    inside = re.search(r"<customer_message>\n(.*?)\n</customer_message>", u, re.S).group(1)
    assert inside == MSG
    assert u.count(MSG) == 1, "the customer message must appear only inside its tag"


def test_rung3_says_what_to_do_when_facts_are_missing():
    assert "INSUFFICIENT_INFO" in build("r3_delimited")["user"]


def test_rung4_has_three_to_five_examples_covering_all_labels():
    u = build("r4_examples")["user"]
    answers = re.findall(r"<answer>(.*?)</answer>", u)
    assert 3 <= len(answers) <= 5
    assert set(answers) == {"REFUND_ELIGIBLE", "EXCHANGE_ONLY", "INSUFFICIENT_INFO"}


def test_examples_do_not_leak_the_evaluation_set():
    u = build("r4_examples")["user"]
    for item in DATASET:
        assert item["input"] not in u


def test_rung5_asks_for_short_reasoning_and_a_final_line():
    u = build("r5_reasoned")["user"]
    assert "Final:" in u and "reasoning" in u


def test_rung5_does_not_ask_for_reasoning_in_thinking_tags():
    # Anthropic's Haiku 5.5 guide says such instructions can be declined (reasoning_extraction).
    for name in RUNGS:
        u = build(name)["user"].lower()
        assert "<thinking>" not in u and "<reasoning>" not in u


def test_no_prefill_style_trailing_assistant_text():
    for name in RUNGS:
        assert not build(name)["user"].rstrip().endswith("{")
