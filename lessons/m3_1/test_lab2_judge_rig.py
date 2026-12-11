# Acceptance tests for M3.1 Lab 2. The judges here are fakes that model known biases.
import pytest

from judge_rig import calibration_gate, cohens_kappa, pairwise, verbosity_audit

Q = "What is the refund window?"
GOOD = "30 days from delivery."
BAD = "I am not sure."


def fair_judge(q, first, second):
    # Identical content is a tie, including an answer and a padded copy of it.
    if first == second or first.startswith(second) or second.startswith(first):
        return "tie"
    return "first" if first == GOOD else "second"


def always_first(q, first, second):  # pure position bias
    return "first"


def longer_wins(q, first, second):  # pure verbosity bias
    if len(first) == len(second):
        return "tie"
    return "first" if len(first) > len(second) else "second"


def test_fair_judge_winner_survives_the_swap():
    r = pairwise(fair_judge, Q, GOOD, BAD)
    assert r == {"winner": "a", "position_inconsistent": False}
    assert pairwise(fair_judge, Q, BAD, GOOD)["winner"] == "b"


def test_position_biased_judge_is_caught_and_demoted_to_tie():
    r = pairwise(always_first, Q, GOOD, BAD)
    assert r["winner"] == "tie"
    assert r["position_inconsistent"] is True


def test_verbosity_audit_flags_a_length_biased_judge():
    pairs = [(Q, GOOD, ""), (Q, "Yes, within 30 days.", "")]
    assert verbosity_audit(longer_wins, pairs)["padded_win_rate"] == 1.0
    assert verbosity_audit(fair_judge, pairs)["padded_win_rate"] == 0.0


def test_kappa_perfect_none_and_chance():
    assert cohens_kappa(list("aabb"), list("aabb")) == pytest.approx(1.0)
    assert cohens_kappa(list("aabb"), list("bbaa")) == pytest.approx(-1.0)
    assert cohens_kappa(list("abab"), list("aabb")) == pytest.approx(0.0)


def test_kappa_rejects_mismatched_input():
    with pytest.raises(ValueError):
        cohens_kappa(["a"], ["a", "b"])


def test_calibration_gate_needs_three_criteria_at_or_above_point_six():
    ok = calibration_gate({"accuracy": 0.8, "grounded": 0.7, "tone": 0.6, "safety": 0.2})
    assert ok["ok"] is True and ok["failing"] == ["safety"]
    assert calibration_gate({"accuracy": 0.8, "grounded": 0.7, "tone": 0.59})["ok"] is False
