"""Acceptance tests, M3.7 Lab 1. Offline. Numbers are hand-calculated from the dated price table."""
import pytest

import cost_model as c


def test_plain_request_cost():
    # 5000 in x $2 + 500 out x $10 per MTok
    assert c.request_cost("claude-sonnet-5-5", 5000, 500) == pytest.approx(0.015)


def test_cached_prefix_uses_the_per_model_read_rate():
    # Sonnet 5.5 cache reads are 0.05x input ($0.10 per MTok), not 0.1x.
    cost = c.request_cost("claude-sonnet-5-5", 500, 500, cache_read=4500)
    assert cost == pytest.approx((500 * 2 + 4500 * 0.10 + 500 * 10) / 1e6)


def test_cache_write_5m_and_1h():
    a = c.request_cost("claude-sonnet-5-5", 0, 0, cache_write_5m=1_000_000)
    b = c.request_cost("claude-sonnet-5-5", 0, 0, cache_write_1h=1_000_000)
    assert a == pytest.approx(2.50) and b == pytest.approx(4.00)


def test_batch_halves_and_stacks_with_caching():
    base = c.request_cost("claude-haiku-5-5", 1000, 200, cache_read=5000)
    assert c.request_cost("claude-haiku-5-5", 1000, 200, cache_read=5000, batch=True) == pytest.approx(base / 2)


def test_us_only_adds_ten_percent():
    base = c.request_cost("claude-opus-5-5", 1000, 1000)
    assert c.request_cost("claude-opus-5-5", 1000, 1000, us_only=True) == pytest.approx(base * 1.1)


def test_haiku_long_prompt_uses_the_higher_rate():
    short = c.request_cost("claude-haiku-5-5", 99_000, 0)
    long_ = c.request_cost("claude-haiku-5-5", 101_000, 0)
    assert short == pytest.approx(99_000 * 0.10 / 1e6)
    assert long_ == pytest.approx(101_000 * 0.50 / 1e6)


def test_long_prompt_threshold_counts_cached_tokens_too():
    # Pricing page (checked 2026-12-09): "A request's prompt length counts all of its input tokens,
    # including cache reads and cache writes."
    cost = c.request_cost("claude-haiku-5-5", 1000, 0, cache_read=100_000)
    assert cost == pytest.approx((1000 * 0.50 + 100_000 * 0.05) / 1e6)


def test_unknown_model_raises():
    with pytest.raises(KeyError):
        c.request_cost("claude-3-opus", 1, 1)


@pytest.mark.parametrize("model", ["claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"])
def test_cache_break_even(model):
    assert c.cache_break_even(model, "5m") == 2    # pays off after one read
    assert c.cache_break_even(model, "1h") == 3    # pays off after two reads


def test_run_and_monthly_cost():
    calls = [dict(model="claude-sonnet-5-5", input_tokens=5000, output_tokens=500)] * 3
    assert c.run_cost(calls) == pytest.approx(0.045)
    assert c.monthly_cost(0.015, 10_000) == 4500.00


# R2-m3b-17
def test_bad_token_counts_and_ttl_raise():
    for bad in (-1000, float("nan"), True, float("inf")):
        with pytest.raises(ValueError):
            c.request_cost("claude-sonnet-5-5", bad, 0)
    with pytest.raises(ValueError):
        c.cache_break_even("claude-sonnet-5-5", "2h")
    with pytest.raises(ValueError):
        c.monthly_cost(0.01, -5)
