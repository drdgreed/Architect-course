# Acceptance tests for M3.1 Lab 1. Learners run these; they do not edit them.
import pytest

from coverage import DIMENSIONS, EvalCase, coverage_report, diagnose_failure

CASES = [
    EvalCase("a1", ("accuracy", "groundedness"), "component"),
    EvalCase("a2", ("accuracy",), "component"),
    EvalCase("a3", ("accuracy",), "end_to_end"),
    EvalCase("g1", ("groundedness",), "component"),
    EvalCase("g2", ("groundedness",), "component"),
    EvalCase("s1", ("safety",), "trajectory"),
    EvalCase("l1", ("latency",), "end_to_end", mode="online"),
]


def test_dimensions_are_the_six_in_the_spec():
    assert set(DIMENSIONS) == {"accuracy", "groundedness", "latency", "cost", "safety", "security"}


def test_counts_each_dimension():
    r = coverage_report(CASES)
    assert r["counts"]["accuracy"] == 3
    assert r["counts"]["groundedness"] == 3
    assert r["counts"]["cost"] == 0
    assert r["total"] == 7


def test_gaps_use_min_cases_threshold():
    r = coverage_report(CASES, min_cases=3)
    assert set(r["gaps"]) == {"latency", "cost", "safety", "security"}
    assert coverage_report(CASES, min_cases=1)["gaps"] == ["cost", "security"]


def test_unknown_dimension_is_rejected():
    with pytest.raises(ValueError):
        coverage_report([EvalCase("x", ("vibes",), "component")])


def test_failure_in_uncovered_dimension_is_not_caught_and_proposes_a_case():
    d = diagnose_failure(CASES, {"dimension": "security", "level": "end_to_end"})
    assert d["caught"] is False
    assert d["new_case"] == {"dimension": "security", "level": "end_to_end", "mode": "offline"}


def test_covered_dimension_at_the_wrong_level_is_still_a_gap():
    # Accuracy is covered, but only end-to-end case a3 sits at that level.
    assert diagnose_failure(CASES, {"dimension": "accuracy", "level": "trajectory"})["caught"] is False
    assert diagnose_failure(CASES, {"dimension": "accuracy", "level": "end_to_end"})["matching_cases"] == ["a3"]
