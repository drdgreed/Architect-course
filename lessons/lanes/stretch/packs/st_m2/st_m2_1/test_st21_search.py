"""ST-2.1 acceptance tests: ReAct versus beam search, with an injected cost meter. Offline."""
import pytest

from fakes import ToyPlannerClient
from search import (BudgetExceeded, CostMeter, Problem, compare, react, replay, tot)

EASY = [Problem(1, 15), Problem(1, 16), Problem(2, 13), Problem(2, 18)]
TRAPS = [Problem(1, 10), Problem(1, 18), Problem(1, 22), Problem(2, 15), Problem(1, 19), Problem(2, 10)]


def meter(cap=None):
    return CostMeter(1.0, 5.0, cap_usd=cap)  # injected prices: USD per million tokens


# ---- the cost meter -------------------------------------------------------------------------
def test_meter_prices_come_from_the_caller():
    m = CostMeter(2.0, 10.0)
    from types import SimpleNamespace as NS
    m.charge(NS(input_tokens=1_000_000, output_tokens=500_000))
    assert m.cost_usd == pytest.approx(2.0 + 5.0)
    assert m.calls == 1


def test_meter_raises_once_the_cap_is_passed():
    from types import SimpleNamespace as NS
    m = CostMeter(1.0, 1.0, cap_usd=0.001)
    m.charge(NS(input_tokens=500, output_tokens=0))
    with pytest.raises(BudgetExceeded):
        m.charge(NS(input_tokens=600, output_tokens=0))


# ---- ReAct ----------------------------------------------------------------------------------
def test_react_uses_one_call_per_step_and_solves_easy_problems():
    c = ToyPlannerClient()
    for p in EASY:
        m = meter()
        r = react(c, m, p)
        assert r.solved and replay(p, r.path)
        assert r.calls == len(r.path)  # one model call per step, no extra


def test_react_without_backtracking_fails_the_trap_problems():
    c = ToyPlannerClient()
    results = [react(c, meter(), p) for p in TRAPS]
    assert sum(r.solved for r in results) <= 1


def test_react_stops_on_an_invalid_action_instead_of_looping():
    r = react(ToyPlannerClient(bad_action=True), meter(), Problem(1, 15))
    assert r.status == "bad_action" and not r.solved and r.calls == 1


# ---- tree search ----------------------------------------------------------------------------
def test_tot_solves_what_react_cannot_and_the_path_replays():
    c = ToyPlannerClient()
    for p in TRAPS:
        r = tot(c, meter(), p, breadth=3, beam=3)
        assert r.solved, p
        assert replay(p, r.path), "the environment, not the model, must confirm the path"


def test_tot_costs_more_calls_than_react_on_the_same_easy_problem():
    c = ToyPlannerClient()
    p = Problem(1, 16)
    assert tot(c, meter(), p).calls > react(c, meter(), p).calls


def test_tot_stops_at_the_cost_cap_and_reports_it():
    c = ToyPlannerClient()
    r = tot(c, meter(cap=0.0003), Problem(1, 44), breadth=3, beam=3)
    assert r.status == "budget" and not r.solved
    assert r.cost_usd <= 0.0003 + 0.0002  # at most one call over, never a runaway


def test_tot_survives_unparseable_scores():
    r = tot(ToyPlannerClient(garbage_scores=True), meter(), Problem(1, 10))
    assert r.status in ("solved", "exhausted")  # no crash; a zero score is allowed to hurt quality


def test_visited_pruning_saves_calls():
    c = ToyPlannerClient()
    p = Problem(1, 44)
    with_pruning = tot(c, meter(), p, prune_visited=True).calls
    without = tot(c, meter(), p, prune_visited=False).calls
    assert with_pruning < without


def test_beam_of_one_and_breadth_of_one_is_a_single_path():
    c = ToyPlannerClient()
    r = tot(c, meter(), Problem(1, 15), breadth=1, beam=1)
    assert r.calls <= 2 * Problem(1, 15).max_steps  # one propose and one score per level at most


def test_start_equal_to_target_costs_nothing():
    c = ToyPlannerClient()
    assert tot(c, meter(), Problem(5, 5)).calls == 0
    assert react(c, meter(), Problem(5, 5)).calls == 0


# ---- the comparison -------------------------------------------------------------------------
def test_compare_reports_quality_and_cost_for_both_methods():
    table = compare(EASY + TRAPS, ToyPlannerClient(), meter)
    r, t = table["react"], table["tot"]
    assert t["solve_rate"] > r["solve_rate"]
    assert t["mean_calls"] > r["mean_calls"]
    assert t["total_cost_usd"] > r["total_cost_usd"]
    assert r["n"] == t["n"] == len(EASY + TRAPS)
    assert t["cost_per_solved_usd"] == pytest.approx(t["total_cost_usd"] / t["solved"])


def test_cost_per_solved_is_none_when_nothing_is_solved():
    table = compare([Problem(50, 3, max_steps=1)], ToyPlannerClient(), meter)
    assert table["react"]["cost_per_solved_usd"] is None


# ---- review fixes (R-lanesb-01): the model's reply shape is checked before use ------------------
from types import SimpleNamespace as _NS


class _Scripted:
    """Answers every call with the given text for one task marker, and a sane reply for the others."""

    def __init__(self, act=None, propose=None, score="5"):
        self.reply = {"act": act, "propose": propose, "score": score}
        self.messages = self

    def create(self, **kw):
        task = kw["messages"][0]["content"].split("\n", 1)[0].replace("TASK: ", "")
        text = self.reply[task]
        return _NS(stop_reason="end_turn", content=[_NS(type="text", text=text)],
                   usage=_NS(input_tokens=10, output_tokens=5))


@pytest.mark.parametrize("reply", ['{"op": ["add7"]}', '{"op": null}', '{"op": 7}', '[1, 2]', 'null', '"add7"'])
def test_react_wrong_shaped_action_is_bad_action_not_a_crash(reply):
    r = react(_Scripted(act=reply), meter(), Problem(1, 15))
    assert r.status == "bad_action" and not r.solved


@pytest.mark.parametrize("reply", ['{"ops": null}', '{"ops": 3}', '{"ops": [["add7"]]}', '{"ops": {"a": 1}}', '[]', 'null'])
def test_tot_wrong_shaped_proposal_ends_exhausted_not_a_crash(reply):
    r = tot(_Scripted(propose=reply), meter(), Problem(1, 15))
    assert r.status == "exhausted" and not r.solved


def test_tot_nan_score_does_not_break_the_ranking():
    r = tot(_Scripted(propose='{"ops": ["add7", "dbl"]}', score="nan"), meter(), Problem(1, 44))
    assert r.status in ("solved", "exhausted")


@pytest.mark.parametrize("cap", [float("nan"), 0, -1, float("inf"), True, "5"])
def test_meter_rejects_a_cap_that_cannot_hold(cap):
    # NaN as a cap would never trip, because every comparison with NaN is false.
    with pytest.raises(ValueError):
        CostMeter(1.0, 5.0, cap_usd=cap)


@pytest.mark.parametrize("price", [float("nan"), -1.0, float("inf"), None, True])
def test_meter_rejects_a_bad_price(price):
    with pytest.raises(ValueError):
        CostMeter(price, 5.0)
