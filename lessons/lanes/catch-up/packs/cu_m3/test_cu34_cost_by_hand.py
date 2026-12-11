"""CU-3.4 acceptance tests: cost arithmetic. Expected numbers are worked by hand in the primer."""
import pytest

from cost_by_hand import models_within_budget, cost, per_day, savings_pct

S = "claude-sonnet-5-5"


def test_the_worked_example_from_the_lesson_is_two_point_six_cents():
    assert cost(S, 8000, 1000) == 0.026


def test_output_costs_five_times_input_on_sonnet():
    assert cost(S, 1000, 0) == 0.002 and cost(S, 0, 1000) == 0.01


@pytest.mark.parametrize("model,expected", [
    ("claude-haiku-5-5", 0.0013),
    ("claude-sonnet-5-5", 0.026),
    ("claude-opus-5-5", 0.052),
    ("claude-fable-5-2", 0.104),
])
def test_the_same_request_on_each_tier(model, expected):
    assert cost(model, 8000, 1000) == expected


def test_a_cache_write_then_cache_reads():
    first = cost(S, 2000, 1000, cache_write_5m=6000)
    later = cost(S, 2000, 1000, cache_read=6000)
    assert first == 0.029 and later == 0.0146


def test_cache_read_rate_differs_by_model():
    assert cost("claude-sonnet-5-5", 0, 0, cache_read=1_000_000) == 0.10
    assert cost("claude-fable-5-2", 0, 0, cache_read=1_000_000) == 0.20
    assert cost("claude-haiku-5-5", 0, 0, cache_read=100_000) == 0.001


def test_batch_takes_half_off_everything():
    assert cost(S, 8000, 1000, batch=True) == 0.013
    assert cost(S, 2000, 1000, cache_read=6000, batch=True) == 0.0073


def test_unknown_model_is_a_key_error_and_negative_counts_are_rejected():
    with pytest.raises(KeyError):
        cost("claude-mystery", 1, 1)
    with pytest.raises(ValueError):
        cost(S, -1, 0)


def test_a_long_haiku_prompt_is_refused_because_it_uses_another_price_row():
    with pytest.raises(ValueError):
        cost("claude-haiku-5-5", 60000, 100, cache_read=50000)
    assert cost("claude-haiku-5-5", 100000, 0) == 0.01  # exactly 100,000 is still the normal row


def test_per_day_is_a_simple_multiplication_rounded_to_cents():
    assert per_day(0.026, 10000) == 260.0
    assert per_day(0.0146, 333) == 4.86


def test_models_within_budget_lists_every_model_within_the_budget():
    assert models_within_budget(0.03, 8000, 1000) == {"claude-haiku-5-5": 0.0013, "claude-sonnet-5-5": 0.026}
    assert models_within_budget(0.0001, 8000, 1000) == {}


def test_savings_pct():
    assert savings_pct(0.026, 0.0146) == 43.8
    assert savings_pct(0.026, 0.026) == 0.0
    assert savings_pct(0.026, 0.052) == -100.0
    with pytest.raises(ValueError):
        savings_pct(0, 1)


# R-LA-08: no rounding before multiplying, a long haiku prompt does not hide the cheapest model, negatives raise.
def test_a_tiny_cost_times_a_million_requests_is_not_rounded_away():
    assert per_day(cost("claude-haiku-5-5", 1, 1), 10 ** 6) == 0.6


def test_a_negative_token_count_raises_instead_of_returning_an_empty_answer():
    with pytest.raises(ValueError):
        models_within_budget(1.0, -1, 10)


def test_the_long_prompt_model_is_left_out_but_the_others_are_kept():
    out = models_within_budget(100.0, 150_000, 100)
    assert "claude-haiku-5-5" not in out and "claude-sonnet-5-5" in out


# R2-lanes-a-19: numbers are validated at the boundary.
@pytest.mark.parametrize("bad", [float("nan"), 0.5, True, "7", -1])
def test_token_counts_must_be_whole_non_negative_numbers(bad):
    with pytest.raises(ValueError):
        cost(S, bad, 0)
    with pytest.raises(ValueError):
        cost(S, 0, bad)


def test_per_day_and_savings_refuse_nan():
    with pytest.raises(ValueError):
        per_day(float("nan"), 10)
    with pytest.raises(ValueError):
        per_day(0.01, 2.5)
    with pytest.raises(ValueError):
        savings_pct(float("nan"), 1)
    with pytest.raises(ValueError):
        savings_pct(1, float("inf"))
