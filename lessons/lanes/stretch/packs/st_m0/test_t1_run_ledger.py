# ST-0.1 acceptance tests: run ledger and conversation cost. Offline; responses are faked.
from types import SimpleNamespace as NS

import pytest
from run_ledger import conversation_cost, max_turns_within_budget, summarize_run


def r(reason, tin=0, tout=0, usage=True):
    return NS(stop_reason=reason, usage=NS(input_tokens=tin, output_tokens=tout) if usage else None)


def test_cost_uses_both_prices_per_million_tokens():
    s = summarize_run([r("end_turn", 1_000_000, 0), r("end_turn", 0, 1_000_000)], 3.0, 15.0)
    assert s["cost_usd"] == pytest.approx(18.0)
    assert (s["input_tokens"], s["output_tokens"], s["calls"]) == (1_000_000, 1_000_000, 2)


def test_every_stop_reason_lands_in_exactly_one_bucket():
    rs = [r("end_turn"), r("stop_sequence"), r("max_tokens"), r("model_context_window_exceeded"), r("refusal"),
          r("tool_use"), r("pause_turn"), r(None), r("something_new")]
    s = summarize_run(rs, 1.0, 1.0)
    assert s["ok"] == [0, 1]
    assert s["truncated"] == [2, 3]
    assert s["refused"] == [4]
    assert s["unfinished"] == [5, 6]
    assert s["unknown"] == [7, 8]
    seen = sum((s[k] for k in ("ok", "truncated", "refused", "unfinished", "unknown")), [])
    assert sorted(seen) == list(range(9))


def test_missing_usage_is_counted_as_zero_and_flagged_not_a_crash():
    s = summarize_run([r("end_turn", 100, 10), r("end_turn", usage=False)], 2.0, 10.0)
    assert s["missing_usage"] == [1]
    assert s["input_tokens"] == 100 and s["calls"] == 2


def test_empty_run_is_all_zero():
    s = summarize_run([], 2.0, 10.0)
    assert s["calls"] == 0 and s["cost_usd"] == 0.0 and s["ok"] == []


def test_a_truncated_reply_still_costs_money():
    s = summarize_run([r("max_tokens", 500, 4096)], 2.0, 10.0)
    assert s["cost_usd"] == pytest.approx((500 * 2.0 + 4096 * 10.0) / 1e6)


def test_one_turn_sends_system_and_one_user_message_only():
    c = conversation_cost(user_tokens=50, reply_tokens=200, turns=1, system_tokens=300, price_in_per_mtok=2.0,
                          price_out_per_mtok=10.0)
    assert c["input_tokens"] == 350 and c["output_tokens"] == 200


def test_history_is_resent_every_turn():
    c = conversation_cost(50, 200, 3, 300, 2.0, 10.0)
    # turn 1: 350, turn 2: 300+100+200=600, turn 3: 300+150+400=850
    assert c["input_tokens"] == 350 + 600 + 850
    assert c["output_tokens"] == 600


def test_cost_grows_faster_than_linearly_in_turns():
    one = conversation_cost(100, 100, 10, 0, 1.0, 0.0)["input_tokens"]
    two = conversation_cost(100, 100, 20, 0, 1.0, 0.0)["input_tokens"]
    assert two > 3 * one


def test_zero_turns_cost_nothing_and_negative_input_is_rejected():
    assert conversation_cost(50, 50, 0, 300, 2.0, 10.0)["cost_usd"] == 0.0
    with pytest.raises(ValueError):
        conversation_cost(-1, 50, 3, 0, 1.0, 1.0)


def test_max_turns_within_budget_is_exact_at_the_boundary():
    args = (100, 100, 0, 1.0, 0.0)  # input only, 1 dollar per million
    cost5 = conversation_cost(100, 100, 5, 0, 1.0, 0.0)["cost_usd"]
    assert max_turns_within_budget(cost5, *args) == 5
    assert max_turns_within_budget(cost5 - 1e-9, *args) == 4
    assert max_turns_within_budget(0.0, *args) == 0


# R-LA-13: cache tokens, and numbers that are not numbers.
def _with_cache(read, write):
    return NS(stop_reason="end_turn", usage=NS(input_tokens=10, output_tokens=5, cache_read_input_tokens=read,
                                               cache_creation_input_tokens=write))


def test_cache_tokens_are_reported_and_the_cost_is_flagged_as_a_floor_when_unpriced():
    s = summarize_run([_with_cache(95_000, 5_000)], 3.0, 15.0)
    assert (s["cache_read_tokens"], s["cache_creation_tokens"]) == (95_000, 5_000)
    assert s["cache_tokens_unpriced"] == 100_000 and s["cost_is_floor"] is True


def test_cache_tokens_are_priced_when_the_prices_are_given():
    s = summarize_run([_with_cache(1_000_000, 1_000_000)], 0.0, 0.0, price_cache_read_per_mtok=0.3,
                      price_cache_write_per_mtok=3.75)
    assert s["cost_usd"] == pytest.approx(4.05) and s["cost_is_floor"] is False


@pytest.mark.parametrize("bad", [float("nan"), -5, True, "10", float("inf")])
def test_unusable_usage_counts_are_listed_as_missing_usage(bad):
    s = summarize_run([NS(stop_reason="end_turn", usage=NS(input_tokens=bad, output_tokens=1))], 1.0, 1.0)
    assert s["missing_usage"] == [0] and s["cost_is_floor"] is True


@pytest.mark.parametrize("price", [float("nan"), float("inf"), -1, True, "3"])
def test_bad_prices_are_refused(price):
    with pytest.raises(ValueError):
        summarize_run([r("end_turn", 1, 1)], price, 1.0)
    with pytest.raises(ValueError):
        conversation_cost(1, 1, 2, 1, 1.0, price)


@pytest.mark.parametrize("budget", [float("nan"), -1.0, float("inf"), True])
def test_a_budget_that_is_not_a_finite_amount_is_refused(budget):
    with pytest.raises(ValueError):
        max_turns_within_budget(budget, 10, 10, 10, 1.0, 1.0)


# R2-lanes-a-22: fractional counts are bad records, and a logged dict response is read.
def test_a_fractional_token_count_is_a_missing_usage_not_a_truncated_number():
    r = NS(stop_reason="end_turn", usage=NS(input_tokens=3.9, output_tokens=5))
    out = summarize_run([r], 1, 1)
    assert out["missing_usage"] == [0] and out["input_tokens"] == 0


def test_a_dict_response_is_read_like_an_object():
    r = {"stop_reason": "end_turn", "usage": {"input_tokens": 100, "output_tokens": 50}}
    out = summarize_run([r], 1, 1)
    assert out["ok"] == [0] and out["input_tokens"] == 100 and out["missing_usage"] == [] and out["unknown"] == []


@pytest.mark.parametrize("kw", [{"turns": 2.5}, {"user_tokens": 0.5}, {"reply_tokens": float("nan")},
                                {"system_tokens": True}, {"turns": None}])
def test_conversation_cost_needs_whole_counts(kw):
    args = dict(user_tokens=10, reply_tokens=10, turns=2, system_tokens=5)
    args.update(kw)
    with pytest.raises(ValueError):
        conversation_cost(price_in_per_mtok=1, price_out_per_mtok=1, **args)
