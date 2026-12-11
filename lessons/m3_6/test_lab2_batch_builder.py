"""Acceptance tests, M3.6 Lab 2. Builds a payload and a cost estimate. Nothing is sent."""
import re

import pytest

import batch_builder as bb
import synth

TEMPLATE = "Write one customer message about {product}, bought {days_since_purchase} days ago."


def scen(n=100):
    return synth.generate_scenarios(n_easy=n, n_medium=0, n_hard=0, n_adversarial=0, seed=1)


def test_payload_shape():
    b = bb.build_batch(scen(5), TEMPLATE)
    assert set(b) == {"requests"} and len(b["requests"]) == 5
    r = b["requests"][0]
    assert set(r) == {"custom_id", "params"}
    assert set(r["params"]) >= {"model", "max_tokens", "messages"}


def test_custom_ids_valid_and_unique():
    b = bb.build_batch(scen(50), TEMPLATE)
    ids = [r["custom_id"] for r in b["requests"]]
    assert len(set(ids)) == 50
    assert all(re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", i) for i in ids)


def test_bad_custom_id_rejected():
    s = scen(1)
    s[0]["scenario_id"] = "has space"
    with pytest.raises(ValueError):
        bb.build_batch(s, TEMPLATE)


def test_default_model_is_the_smallest_tier():
    assert bb.build_batch(scen(1), TEMPLATE)["requests"][0]["params"]["model"] == "claude-haiku-5-5"


def test_unpriced_model_rejected():
    with pytest.raises(ValueError):
        bb.build_batch(scen(1), TEMPLATE, model="made-up-model")


def test_cost_estimate_matches_hand_calculation():
    b = bb.build_batch(scen(100), TEMPLATE)
    # 100 x (400 in x $0.05 + 150 out x $0.25) / 1e6
    assert bb.estimate_cost(b, 400, 150) == pytest.approx(0.00575, abs=1e-9)


def test_batch_discount_is_half():
    b = bb.build_batch(scen(10), TEMPLATE)
    assert bb.estimate_cost(b, 400, 150, batch_discount=False) == pytest.approx(
        2 * bb.estimate_cost(b, 400, 150))


def test_spend_cap_blocks_an_expensive_run():
    b = bb.build_batch(scen(100), TEMPLATE, model="claude-opus-5-5")
    cost = bb.estimate_cost(b, 4000, 1500)
    with pytest.raises(RuntimeError):
        bb.assert_within_cap(cost, 0.01)


def test_cap_allows_a_cheap_run():
    b = bb.build_batch(scen(100), TEMPLATE)
    bb.assert_within_cap(bb.estimate_cost(b, 400, 150), 0.50)


# ---- review fix R-m3b-17: the estimate and the cap are about the payload, not a typed guess
def test_a_huge_prompt_cannot_hide_behind_a_small_typed_token_count():
    b = bb.build_batch(scen(1), "{product} " + "x" * 400000)
    assert bb.estimate_cost(b, 400, 150) > 0.005            # typed "400 tokens" would give 0.0000575
    with pytest.raises(RuntimeError):
        bb.assert_within_cap(bb.worst_case_cost(b), 0.001)


def test_worst_case_uses_max_tokens_as_the_output_ceiling():
    b = bb.build_batch(scen(10), TEMPLATE, max_tokens=200)
    assert bb.worst_case_cost(b) >= bb.estimate_cost(b, 0, 200) - 1e-9


@pytest.mark.parametrize("bad", [-1, float("nan"), float("inf"), True])
def test_token_counts_and_max_tokens_are_validated(bad):
    b = bb.build_batch(scen(2), TEMPLATE)
    with pytest.raises(ValueError):
        bb.estimate_cost(b, bad, 100)
    with pytest.raises(ValueError):
        bb.build_batch(scen(2), TEMPLATE, max_tokens=bad)


# R2-m3b-14
def test_trailing_newline_in_an_id_is_rejected():
    s = scen(1)
    s[0]["scenario_id"] = s[0]["scenario_id"] + "\n"
    with pytest.raises(ValueError):
        bb.build_batch(s, TEMPLATE)


def test_duplicate_custom_ids_are_rejected():
    s = scen(2)
    s[1]["scenario_id"] = s[0]["scenario_id"]
    with pytest.raises(ValueError):
        bb.build_batch(s, TEMPLATE)
