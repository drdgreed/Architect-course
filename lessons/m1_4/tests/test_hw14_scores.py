"""HW-1.4 acceptance tests: before/after scores for a re-ranker on the same golden set.

Reads, from the current directory:
  hw14_baseline_scores.json   and   hw14_reranked_scores.json
      each: {"context_precision", "context_recall", "faithfulness", "answer_relevancy", "n"}
  hw14_notes.md               your interpretation (3 sentences or more)
Rules (from spec HW-1.4): both runs use the same golden set (same n, at least 25); all four metrics present in both;
context precision rises by at least 0.05, or hw14_notes.md explains why it did not; faithfulness does not fall by more than 0.03.
"""
import json
from pathlib import Path

import pytest

METRICS = ("context_precision", "context_recall", "faithfulness", "answer_relevancy")


def load(name):
    p = Path(name)
    if not p.exists():
        pytest.fail("%s not found in the current directory" % name)
    return json.loads(p.read_text())


def test_both_runs_have_all_metrics_on_the_same_25_plus_questions():
    base, new = load("hw14_baseline_scores.json"), load("hw14_reranked_scores.json")
    for scores in (base, new):
        assert all(isinstance(scores.get(m), (int, float)) and 0 <= scores[m] <= 1 for m in METRICS)
    assert base["n"] == new["n"] and base["n"] >= 25


def test_precision_improves_or_the_notes_explain_why_not():
    base, new = load("hw14_baseline_scores.json"), load("hw14_reranked_scores.json")
    if new["context_precision"] - base["context_precision"] >= 0.05:
        return
    notes = Path("hw14_notes.md")
    assert notes.exists() and len(notes.read_text().split()) >= 40, \
        "Precision did not rise by 0.05; hw14_notes.md must explain why (at least 40 words)."


def test_faithfulness_did_not_degrade():
    base, new = load("hw14_baseline_scores.json"), load("hw14_reranked_scores.json")
    assert new["faithfulness"] >= base["faithfulness"] - 0.03 - 1e-9  # a drop of exactly 3 points passes


def test_notes_are_substantive():
    notes = Path("hw14_notes.md")
    assert notes.exists() and len(notes.read_text().split()) >= 40
