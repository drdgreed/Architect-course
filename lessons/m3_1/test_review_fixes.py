# Regression tests for the code-review findings on M3.1 (R-M2M3A-32 to 36).

import pytest

from coverage import EvalCase, coverage_report
from end_state import Check, grade_end_state, regression_gate
from experiment import pass_at_k, plan_trials, trials_needed, wilson_interval
from judge_rig import calibration_gate, pairwise, verbosity_audit

ALL_OK = {"safety": 1.0, "factual_accuracy": 0.95, "task_success": 0.9, "trajectory": 0.9, "judge_overall": 0.9}


# --- R-M2M3A-32 --------------------------------------------------------------------------------
@pytest.mark.parametrize("layer", ["safety", "factual_accuracy", "task_success"])
def test_nan_on_a_blocking_layer_blocks_the_build(layer):
    code, msgs = regression_gate(dict(ALL_OK, **{layer: float("nan")}))
    assert code == 1 and any("BLOCK" in m for m in msgs)


def test_a_blocking_layer_missing_from_the_caller_thresholds_blocks():
    code, msgs = regression_gate({"judge_overall": 0.9, "safety": 0.0}, {"judge_overall": 0.7})
    assert code == 1 and any(m.startswith("NO_THRESHOLD") for m in msgs)


def test_an_empty_threshold_dict_does_not_pass():
    assert regression_gate(ALL_OK, {})[0] == 1


def test_nan_threshold_is_rejected_and_a_clean_run_still_passes():
    with pytest.raises(ValueError):
        regression_gate(ALL_OK, dict(ALL_OK, safety=float("nan")))
    assert regression_gate(ALL_OK) == (0, [])


def test_a_string_or_bool_score_blocks():
    assert regression_gate(dict(ALL_OK, safety="1.0"))[0] == 1
    assert regression_gate(dict(ALL_OK, safety=True))[0] == 1


# --- R-M2M3A-34 --------------------------------------------------------------------------------
def test_an_empty_check_list_is_an_error_not_a_pass():
    with pytest.raises(ValueError):
        grade_end_state({"state": {}}, [])


def test_non_positive_weights_are_rejected():
    for w in (0, -1, float("nan")):
        with pytest.raises(ValueError):
            grade_end_state({"state": {"a": 1}}, [Check("c", "a", 1, weight=w)])


def test_true_is_not_one_and_dotted_keys_are_reachable():
    assert not grade_end_state({"state": {"flag": 1}}, [Check("c", "flag", True)])["passed"]
    assert not grade_end_state({"state": {"flag": True}}, [Check("c", "flag", 1)])["passed"]
    state = {"orders": {"ORD-1.5": {"status": "open"}}}
    assert grade_end_state({"state": state}, [Check("c", ("orders", "ORD-1.5", "status"), "open")])["passed"]


# --- R-M2M3A-35 --------------------------------------------------------------------------------
def test_nan_kappa_fails_instead_of_dropping_out():
    r = calibration_gate({"a": 0.9, "b": 0.8, "c": 0.7, "d": float("nan")}, min_passing=4)
    assert r["ok"] is False and "d" in r["failing"]


def test_a_kappa_from_a_handful_of_items_does_not_pass():
    kappas = {"a": 0.9, "b": 0.8, "c": 0.7}
    assert calibration_gate(kappas, n_by_criterion={"a": 100, "b": 100, "c": 6})["ok"] is False
    assert calibration_gate(kappas, n_by_criterion={"a": 100, "b": 100, "c": 100})["ok"] is True
    assert calibration_gate(kappas)["sample_size_checked"] is False


def test_a_judge_that_always_prefers_the_short_answer_is_visible():
    def short_wins(q, first, second):
        return "first" if len(first) < len(second) else ("second" if len(second) < len(first) else "tie")
    r = verbosity_audit(short_wins, [("q", "A real answer.", "")])
    assert r["padded_win_rate"] == 0.0 and r["short_win_rate"] == 1.0


def test_an_empty_pair_list_and_an_unexpected_verdict_raise_clear_errors():
    with pytest.raises(ValueError):
        verbosity_audit(lambda q, a, b: "tie", [])
    with pytest.raises(ValueError, match="First"):
        pairwise(lambda q, a, b: "First", "q", "a", "b")


# --- R-M2M3A-36 --------------------------------------------------------------------------------
def test_zero_noise_still_needs_two_trials():
    assert trials_needed(0.0, 0.1) == 2


def test_plan_trials_uses_exact_money():
    assert plan_trials(1, 0.10, 0.30, configs=1)["trials_per_case"] == 3
    assert plan_trials(1, 0.10, 0.05, configs=1)["affordable"] is False
    with pytest.raises(ValueError):
        plan_trials(1, 0.0, 1.0)


def test_wilson_and_pass_at_k_validate_their_inputs():
    with pytest.raises(ValueError):
        wilson_interval(11, 10)
    with pytest.raises(ValueError):
        wilson_interval(-1, 10)
    with pytest.raises(ValueError):
        pass_at_k(1.5, 3)


def test_one_case_cannot_fill_a_three_case_gap_by_repeating_a_dimension():
    cases = [EvalCase("c1", ("safety", "safety", "safety"), "component")]
    assert "safety" in coverage_report(cases)["gaps"]


def test_unknown_level_or_mode_is_rejected():
    with pytest.raises(ValueError):
        coverage_report([EvalCase("c1", ("safety",), "nonsense")])
    with pytest.raises(ValueError):
        coverage_report([EvalCase("c1", ("safety",), "component", mode="live")])
