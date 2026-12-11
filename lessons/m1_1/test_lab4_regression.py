# Acceptance tests for M1.1 Lab 4 (MP-1): regression gate and comparison table. Offline.
import os

import pytest

from conftest import DATA
from evalkit import comparison_table, gate, load_jsonl, regressions, run_eval

DATASET = load_jsonl(os.path.join(DATA, "returns_30.jsonl"))


def perfect_call(prompt):
    for d in DATASET:
        if d["input"] in prompt:
            return d["expected"]
    return "???"


def test_regressions_and_gate():
    old = [{"id": "1", "correct": True}, {"id": "2", "correct": True}, {"id": "3", "correct": False}]
    new = [{"id": "1", "correct": True}, {"id": "2", "correct": False}, {"id": "3", "correct": True}]
    assert regressions(old, new) == ["2"]
    reasons = gate(old, new, min_accuracy=0.5, max_regressions=0)
    assert len(reasons) == 1 and "regressions" in reasons[0]
    assert gate(old, old, min_accuracy=0.5) == []
    assert "accuracy" in gate(old, old, min_accuracy=0.9)[0]


def test_comparison_table_is_markdown_with_one_row_per_variant():
    rows = run_eval(DATASET, {"a": lambda it: it["input"], "b": lambda it: "Q: " + it["input"]}, perfect_call)
    lines = comparison_table(rows).splitlines()
    assert lines[0].startswith("| variant") and len(lines) == 4
    assert "100%" in lines[2]


def _rows(*pairs):
    return [{"id": i, "correct": c} for i, c in pairs]


def test_the_gate_refuses_runs_it_cannot_compare():  # R2-lessons-m0-m1-02
    old = _rows(("1", True), ("2", True))
    for new in (_rows(("1", True)),                       # item 2 vanished
                _rows(("1", True), ("x", True)),          # different ids
                _rows(("1", True), ("2", True), ("2", False))):  # one id twice: variants mixed
        with pytest.raises(ValueError):
            gate(old, new, min_accuracy=0.1)
    with pytest.raises(ValueError):
        gate(_rows(("a", True), ("a", False)), _rows(("a", True)), min_accuracy=0.1)
