# Acceptance tests for M3.1 Lab 3: comparing two configurations within a sample and cost budget.
import pytest

from experiment import (
    pass_at_k, pass_hat_k, paired_bootstrap_diff, plan_trials, run_to_run_sd,
    trials_needed, verdict, wilson_interval,
)


def test_pass_at_k_and_pass_hat_k_match_the_published_worked_example():
    # Anthropic's evals article: 75% per trial gives about 42% for three passes in a row.
    assert pass_hat_k(0.75, 3) == pytest.approx(0.421875)
    assert pass_at_k(0.75, 3) == pytest.approx(1 - 0.25 ** 3)


def test_wilson_interval_is_inside_zero_one_and_narrows_with_n():
    lo1, hi1 = wilson_interval(8, 10)
    lo2, hi2 = wilson_interval(80, 100)
    assert 0 <= lo1 < 0.8 < hi1 <= 1
    assert (hi2 - lo2) < (hi1 - lo1)
    assert wilson_interval(0, 5)[0] == 0.0
    with pytest.raises(ValueError):
        wilson_interval(1, 0)


def test_bootstrap_is_deterministic_for_a_seed_and_detects_a_clear_win():
    a = [0.2, 0.4, 0.3, 0.5, 0.2, 0.4, 0.3, 0.5]
    b = [x + 0.3 for x in a]
    r1 = paired_bootstrap_diff(a, b, seed=7)
    assert r1 == paired_bootstrap_diff(a, b, seed=7)
    assert r1[0] == pytest.approx(0.3)
    assert verdict(r1[1], r1[2]) == "b_better"


def test_noise_only_difference_is_inconclusive():
    a = [0.5, 0.6, 0.4, 0.5, 0.6, 0.4]
    b = [0.6, 0.5, 0.5, 0.4, 0.5, 0.5]
    _, lo, hi = paired_bootstrap_diff(a, b, seed=1)
    assert verdict(lo, hi) == "inconclusive"


def test_bootstrap_requires_paired_data():
    with pytest.raises(ValueError):
        paired_bootstrap_diff([0.1], [0.1, 0.2])


def test_trials_needed_grows_with_noise_and_shrinks_with_effect():
    assert trials_needed(0.2, 0.1) == 63
    assert trials_needed(0.2, 0.2) < trials_needed(0.2, 0.1) < trials_needed(0.4, 0.1)


def test_plan_trials_stays_inside_the_budget():
    plan = plan_trials(n_cases=40, cost_per_trial_usd=0.01, budget_usd=10.0)
    assert plan["trials_per_case"] == 12
    assert plan["spend_usd"] <= 10.0
    assert plan_trials(40, 1.0, 10.0)["trials_per_case"] == 0  # unaffordable is reported, not hidden


def test_run_to_run_sd_is_zero_for_a_deterministic_agent():
    assert run_to_run_sd([[1, 1, 1], [0, 0, 0]]) == 0.0
    assert run_to_run_sd([[1, 0, 1, 0]]) > 0.5
