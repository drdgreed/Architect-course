# Acceptance tests for M0.1 Lab 1. Learners run these; they do not write them.
import pytest
from llm_basics import estimate_cost


def test_cost_matches_published_price_example():
    # 10,000 input and 2,000 output tokens at $2 / $10 per MTok = $0.02 + $0.02
    assert estimate_cost(10_000, 2_000, 2.0, 10.0) == pytest.approx(0.04)


def test_zero_tokens_cost_nothing():
    assert estimate_cost(0, 0, 2.0, 10.0) == 0.0


def test_output_tokens_cost_more_than_input_tokens_at_same_count():
    assert estimate_cost(0, 1000, 2.0, 10.0) > estimate_cost(1000, 0, 2.0, 10.0)


def test_negative_tokens_rejected():
    with pytest.raises(ValueError):
        estimate_cost(-1, 0, 2.0, 10.0)
