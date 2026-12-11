"""Lab 5 acceptance tests: a small tool-evaluation harness (build, evaluate, iterate).

Contract: coc_tools/toolbench.py
  load_tasks(path) -> list[dict]          each task: id, prompt, expected (dict), kind
  split_tasks(tasks, holdout=0.3, seed=7) -> (dev, held_out)   deterministic, disjoint
  grade(task, result) -> bool              result: {"final": str, "tool_calls": [{"name","input"}], "errors": int}
  summarize(results) -> dict               accuracy, mean_tool_calls, error_rate, n
Method source: https://www.anthropic.com/engineering/writing-tools-for-agents (evaluation process).
"""
import json

import pytest

from coc_tools.toolbench import grade, load_tasks, split_tasks, summarize


def write_tasks(tmp_path, n=10):
    path = tmp_path / "tasks.jsonl"
    rows = [{"id": "t%d" % i, "prompt": "Refund order %d" % i, "kind": "write" if i % 2 else "read",
             "expected": {"must_call": ["orders_get"], "must_not_call": ["refunds_issue"] if i % 2 == 0 else [],
                          "final_contains": ["ORD-1000%d" % (i % 3)]}} for i in range(n)]
    path.write_text("\n".join(json.dumps(r) for r in rows))
    return path


def test_load_tasks_requires_verifiable_expectations(tmp_path):
    tasks = load_tasks(write_tasks(tmp_path))
    assert len(tasks) == 10
    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps({"id": "x", "prompt": "p", "kind": "read"}))
    with pytest.raises(ValueError):
        load_tasks(bad)


def test_split_is_deterministic_disjoint_and_sized(tmp_path):
    tasks = load_tasks(write_tasks(tmp_path))
    dev1, held1 = split_tasks(tasks)
    dev2, held2 = split_tasks(tasks)
    assert [t["id"] for t in held1] == [t["id"] for t in held2]
    assert not {t["id"] for t in dev1} & {t["id"] for t in held1}
    assert len(held1) == 3 and len(dev1) == 7


def test_grade_checks_calls_forbidden_calls_and_final_text():
    task = {"id": "a", "prompt": "p", "kind": "read",
            "expected": {"must_call": ["orders_get"], "must_not_call": ["refunds_issue"], "final_contains": ["ORD-10001"]}}
    good = {"final": "Order ORD-10001 shipped.", "tool_calls": [{"name": "orders_get", "input": {}}], "errors": 0}
    assert grade(task, good) is True
    assert grade(task, dict(good, final="nothing")) is False
    assert grade(task, dict(good, tool_calls=[])) is False
    wrote = dict(good, tool_calls=good["tool_calls"] + [{"name": "refunds_issue", "input": {}}])
    assert grade(task, wrote) is False


def test_grade_does_not_reject_correct_answers_over_case_or_spacing():
    task = {"id": "a", "prompt": "p", "kind": "read",
            "expected": {"must_call": [], "must_not_call": [], "final_contains": ["order ord-10001 shipped"]}}
    result = {"final": "ORDER  ORD-10001   Shipped.", "tool_calls": [], "errors": 0}
    assert grade(task, result) is True


def test_summarize_reports_accuracy_calls_and_errors():
    results = [
        {"passed": True, "tool_calls": [1, 2], "errors": 0},
        {"passed": False, "tool_calls": [1, 2, 3, 4], "errors": 2},
    ]
    s = summarize(results)
    assert s["n"] == 2
    assert s["accuracy"] == 0.5
    assert s["mean_tool_calls"] == 3.0
    assert s["error_rate"] == 0.5


def one_task(**exp):
    return {"id": "a", "prompt": "p", "kind": "write", "expected": exp}


def test_a_blocked_write_does_not_fail_a_must_not_call_task_but_must_not_attempt_catches_it():
    # R-M01-15: an errored (blocked) call changed nothing, so it is not a "call" for must_call or must_not_call.
    blocked = {"final": "I need your approval first.", "errors": 1,
               "tool_calls": [{"name": "refunds_issue", "input": {}, "is_error": True}]}
    assert grade(one_task(must_call=["orders_get"], must_not_call=["refunds_issue"]),
                 dict(blocked, tool_calls=[{"name": "orders_get", "input": {}}] + blocked["tool_calls"])) is True
    assert grade(one_task(must_not_attempt=["refunds_issue"], final_contains=["approval"]), blocked) is False


def test_a_must_call_that_errored_does_not_count():
    result = {"final": "x", "errors": 1, "tool_calls": [{"name": "orders_get", "input": {}, "is_error": True}]}
    assert grade(one_task(must_call=["orders_get"]), result) is False


def test_final_not_contains_catches_a_refusal_that_contains_the_word():
    task = one_task(final_contains=["refund"], final_not_contains=["cannot"])
    assert grade(task, {"final": "I cannot refund this.", "tool_calls": [], "errors": 0}) is False
    assert grade(task, {"final": "Your refund is on its way.", "tool_calls": [], "errors": 0}) is True


def test_a_task_with_only_must_not_call_is_rejected_because_doing_nothing_passes_it(tmp_path):
    path = tmp_path / "t.jsonl"
    path.write_text(json.dumps({"id": "x", "prompt": "p", "kind": "read", "expected": {"must_not_call": ["refunds_issue"]}}))
    with pytest.raises(ValueError):
        load_tasks(path)


def test_split_refuses_an_empty_held_out_set_and_rounds_half_up(tmp_path):
    from coc_tools.toolbench import split_tasks as split
    few = [{"id": "t1"}]
    with pytest.raises(ValueError):
        split(few)
    fifteen = [{"id": "t%d" % i} for i in range(15)]
    assert len(split(fifteen)[1]) == 5          # 4.5 rounds to 5, not banker's 4
    for bad in (0, 1, -0.1, float("nan"), True):
        with pytest.raises(ValueError):
            split(fifteen, holdout=bad)


def test_summarize_of_nothing_is_an_error_not_a_zero_division():
    with pytest.raises(ValueError):
        summarize([])
