# Regression tests for the code-review findings on M3.1 (R-M2M3A-32 to 36).

import pytest

from end_state import Check, grade_end_state, regression_gate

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








# --- R-M2M3A-36 --------------------------------------------------------------------------------








