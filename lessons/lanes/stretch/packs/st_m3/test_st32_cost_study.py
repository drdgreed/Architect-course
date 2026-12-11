# Acceptance tests for ST-3.2: a cost optimization study with a stated SLO, measured on fakes.
# Reads cost_study.py from LAB_DIR; uses the provided cost_fakes.py. Prices are the dated table in lesson M3.7.
import pytest

import cost_fakes as cf
import cost_study as cs

S, H, O = cf.MID, cf.SMALL, cf.LARGE
SLO = {"max_cost_per_request_usd": 0.004, "p95_latency_ms": 4000, "min_eval_score": 0.90}


class Scripted(object):
    """A stub model: responses[(model, request id)] = (correct, confidence); default is correct with high confidence."""

    def __init__(self, responses=None, latency=1000):
        self.responses, self.latency, self.calls = responses or {}, latency, []

    def call(self, model, req):
        self.calls.append(model)
        correct, conf = self.responses.get((model, req.id), (True, 0.95))
        return cf.Response(req.out_tokens, correct, conf, self.latency)


def req(i="r1", t=0.0, intent="faq", prefix=3000, new=500, out=200, deferrable=False, difficulty="easy"):
    return cf.Request(i, intent, difficulty, prefix, new, out, deferrable, t)


def usd(model, uncached=0, out=0, read=0, write=0, batch=False):
    return cs.request_cost(model, uncached, out, cache_read=read, cache_write_5m=write, batch=batch)


# --- prices ---------------------------------------------------------------------------------------

def test_price_table_is_dated_and_cache_read_uses_the_model_rate():
    assert cs.PRICES_AS_OF == "2026-12-09"
    # Sonnet 5.5 reads at 0.05x of $2 = $0.10 per million, not the 0.1x that older models use.
    assert cs.request_cost(S, 500, 500, cache_read=4500) == pytest.approx(0.00645)


def test_batch_halves_and_unknown_models_are_rejected():
    assert cs.request_cost(S, 1000, 100, batch=True) == pytest.approx(cs.request_cost(S, 1000, 100) / 2)
    with pytest.raises(KeyError):
        cs.request_cost("claude-unknown", 1, 1)


def test_haiku_long_prompt_rate_counts_cache_tokens():
    short = cs.request_cost(H, 1000, 100)
    long_ = cs.request_cost(H, 1000, 100, cache_read=100_001)
    assert long_ > short * 5


# --- simulate: caching ----------------------------------------------------------------------------

def test_baseline_bills_every_token_at_the_mid_tier_without_caching():
    rec = cs.simulate([req()], cs.Arm(), Scripted())[0]
    assert rec["models"] == [S] and rec["cost_usd"] == pytest.approx(usd(S, 3500, 200))
    assert rec["cacheable_calls"] == 0


def test_second_request_inside_the_ttl_reads_the_cache_and_the_first_writes_it():
    recs = cs.simulate([req("a", 0), req("b", 100)], cs.Arm(cache=True), Scripted())
    assert recs[0]["cost_usd"] == pytest.approx(usd(S, 500, 200, write=3000))
    assert recs[1]["cost_usd"] == pytest.approx(usd(S, 500, 200, read=3000))
    assert recs[1]["cache_hits"] == 1 and recs[0]["cache_hits"] == 0


def test_a_cache_read_refreshes_the_ttl_and_an_idle_gap_expires_it():
    recs = cs.simulate([req("a", 0), req("b", 200), req("c", 400), req("d", 1000)], cs.Arm(cache=True), Scripted())
    assert [r["cache_hits"] for r in recs] == [0, 1, 1, 0]      # c hits because b refreshed the entry; d is 600 s later
    assert recs[3]["cost_usd"] == pytest.approx(usd(S, 500, 200, write=3000))


def test_a_prefix_below_the_minimum_is_not_cached_and_raises_no_error():
    recs = cs.simulate([req("a", 0, prefix=400), req("b", 10, prefix=400)], cs.Arm(cache=True), Scripted())
    assert all(r["cache_hits"] == 0 and r["cacheable_calls"] == 0 for r in recs)
    assert recs[1]["cost_usd"] == pytest.approx(usd(S, 900, 200))


def test_each_model_has_its_own_cache_entry():
    r = [req("a", 0, intent="faq"), req("b", 10, intent="policy")]
    recs = cs.simulate(r, cs.Arm(cache=True, route=True), Scripted())
    assert recs[0]["models"] == [H] and recs[1]["models"] == [S]
    assert recs[1]["cache_hits"] == 0     # a Haiku entry does not serve a Sonnet call


# --- simulate: routing and cascade ----------------------------------------------------------------

def test_routing_starts_at_the_tier_for_the_intent():
    recs = cs.simulate([req("a", 0, intent="faq"), req("b", 1, intent="refund")], cs.Arm(route=True), Scripted())
    assert recs[0]["models"] == [H] and recs[1]["models"] == [S]


def test_low_confidence_escalates_and_every_attempt_is_billed():
    llm = Scripted({(H, "a"): (False, 0.4)})
    rec = cs.simulate([req("a", 0, intent="faq")], cs.Arm(route=True), llm)[0]
    assert rec["models"] == [H, S] and rec["correct"] is True
    assert rec["cost_usd"] == pytest.approx(usd(H, 3500, 200) + usd(S, 3500, 200))
    assert rec["latency_ms"] == 2000


def test_confidence_at_the_threshold_is_accepted_and_large_is_final():
    rec = cs.simulate([req("a", 0, intent="faq")], cs.Arm(route=True), Scripted({(H, "a"): (False, 0.7)}))[0]
    assert rec["models"] == [H] and rec["correct"] is False
    llm = Scripted({(H, "b"): (False, 0.1), (S, "b"): (False, 0.1), (O, "b"): (False, 0.1)})
    rec = cs.simulate([req("b", 0, intent="faq")], cs.Arm(route=True), llm)[0]
    assert rec["models"] == [H, S, O]


def test_a_route_function_can_be_injected_and_a_zero_threshold_never_escalates():
    llm = Scripted({(H, "a"): (False, 0.1)})
    arm = cs.Arm(route=True, cascade_threshold=0.0)
    rec = cs.simulate([req("a", 0, intent="refund")], arm, llm, route_fn=lambda r: H)[0]
    assert rec["models"] == [H] and rec["correct"] is False


# --- simulate: batching ---------------------------------------------------------------------------

def test_deferrable_work_is_billed_at_half_and_never_uses_the_cache():
    recs = cs.simulate([req("a", 0, deferrable=True), req("b", 10, deferrable=True)], cs.Arm(batch=True, cache=True), Scripted())
    for r in recs:
        assert r["batch"] and r["cost_usd"] == pytest.approx(usd(S, 3500, 200, batch=True)) and r["cache_hits"] == 0


def test_work_that_is_not_deferrable_is_not_batched():
    rec = cs.simulate([req("a", 0, deferrable=False)], cs.Arm(batch=True), Scripted())[0]
    assert not rec["batch"] and rec["cost_usd"] == pytest.approx(usd(S, 3500, 200))


def test_p95_is_nearest_rank_over_interactive_requests_only():
    assert cs.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert cs.percentile(list(range(1, 21)), 95) == 19
    assert cs.percentile([], 95) == 0.0
    recs = [{"cost_usd": 1, "latency_ms": 100, "correct": True, "batch": False, "cache_hits": 0, "cacheable_calls": 0},
            {"cost_usd": 1, "latency_ms": 90000, "correct": True, "batch": True, "cache_hits": 0, "cacheable_calls": 0}]
    s = cs.summarize(recs)
    assert s["p95_ms"] == 100 and s["batch_share"] == 0.5 and s["cost_per_request_usd"] == 1


def test_summary_of_nothing_interactive_has_zero_p95():
    only_batch = [{"cost_usd": 1, "latency_ms": 5, "correct": True, "batch": True, "cache_hits": 0, "cacheable_calls": 0}]
    assert cs.summarize(only_batch)["p95_ms"] == 0.0


def test_cache_hit_rate_counts_only_cacheable_calls():
    recs = cs.simulate([req("a", 0, prefix=400), req("b", 1, prefix=400)], cs.Arm(cache=True), Scripted())
    assert cs.summarize(recs)["cache_hit_rate"] == 0.0
    recs = cs.simulate([req("a", 0), req("b", 1), req("c", 2)], cs.Arm(cache=True), Scripted())
    assert cs.summarize(recs)["cache_hit_rate"] == pytest.approx(2 / 3, abs=1e-4)


# --- SLO verdict ----------------------------------------------------------------------------------

BASE = {"cost_per_request_usd": 0.008, "p95_ms": 3000, "eval_score": 0.94, "cache_hit_rate": 0.0}


def opt(**kw):
    d = {"cost_per_request_usd": 0.003, "p95_ms": 3100, "eval_score": 0.94, "cache_hit_rate": 0.8}
    d.update(kw)
    return d


def test_verdict_passes_when_every_bar_holds():
    v = cs.slo_verdict(BASE, opt(), SLO, uses_cache=True)
    assert v["passes"] and v["failures"] == [] and v["deltas"]["cost_delta_pct"] == -62.5


@pytest.mark.parametrize("change,failure", [
    ({"eval_score": 0.91}, "quality regression"),
    ({"p95_ms": 3700}, "latency regression"),
    ({"cost_per_request_usd": 0.0041}, "cost over SLO"),
    ({"p95_ms": 4100}, "latency over SLO"),
])
def test_each_bar_fails_for_its_own_reason(change, failure):
    assert failure in cs.slo_verdict(BASE, opt(**change), SLO)["failures"]


def test_quality_under_the_slo_floor_fails_even_if_the_baseline_was_also_low():
    low = dict(BASE, eval_score=0.85)
    assert "quality under SLO" in cs.slo_verdict(low, opt(eval_score=0.85), SLO)["failures"]


def test_a_small_score_drop_inside_tolerance_passes():
    assert cs.slo_verdict(BASE, opt(eval_score=0.92), SLO)["passes"]


def test_a_cache_with_a_low_hit_rate_warns_but_does_not_fail():
    v = cs.slo_verdict(BASE, opt(cache_hit_rate=0.1), SLO, uses_cache=True)
    assert v["passes"] and v["warnings"]
    assert not cs.slo_verdict(BASE, opt(cache_hit_rate=0.1), SLO, uses_cache=False)["warnings"]


# --- the study ------------------------------------------------------------------------------------

ARMS = {"cache": cs.Arm(cache=True), "route": cs.Arm(route=True), "batch": cs.Arm(batch=True),
        "all": cs.Arm(cache=True, route=True, batch=True)}


@pytest.fixture(scope="module")
def report():
    w = cf.make_workload(7, 400)
    return cs.study(w, lambda: cf.FakeLLM(1), SLO, ARMS)


def test_the_report_states_the_slo_the_prices_date_and_the_baseline(report):
    assert report["slo"] == SLO and report["prices_as_of"] == "2026-12-09" and report["n"] == 400
    assert set(report["arms"]) == set(ARMS) and report["baseline"]["cache_hit_rate"] == 0.0


def test_every_single_technique_is_cheaper_than_the_baseline_and_the_combination_cheapest(report):
    base = report["baseline"]["cost_per_request_usd"]
    costs = {k: v["summary"]["cost_per_request_usd"] for k, v in report["arms"].items()}
    assert all(c < base for c in costs.values())
    assert costs["all"] == min(costs.values())


def test_the_recommendation_is_the_cheapest_arm_that_passes_the_slo(report):
    passing = {k: v["summary"]["cost_per_request_usd"] for k, v in report["arms"].items() if v["verdict"]["passes"]}
    assert report["recommendation"] == min(passing, key=passing.get)
    assert report["arms"]["batch"]["verdict"]["passes"] is False     # 10 percent saving cannot reach the cost bar


def test_an_impossible_slo_gives_no_recommendation():
    w = cf.make_workload(7, 100)
    r = cs.study(w, lambda: cf.FakeLLM(1), dict(SLO, max_cost_per_request_usd=0.0001), ARMS)
    assert r["recommendation"] is None


def test_the_same_seed_gives_the_same_numbers():
    a = cs.study(cf.make_workload(3, 120), lambda: cf.FakeLLM(2), SLO, ARMS)
    b = cs.study(cf.make_workload(3, 120), lambda: cf.FakeLLM(2), SLO, ARMS)
    assert a == b


def test_a_router_that_always_picks_the_small_tier_without_escalation_is_caught():
    w = cf.make_workload(7, 400)
    base = cs.summarize(cs.simulate(w, cs.Arm(), cf.FakeLLM(1)))
    recs = cs.simulate(w, cs.Arm(route=True, cascade_threshold=0.0), cf.FakeLLM(1), route_fn=lambda q: H)
    v = cs.slo_verdict(base, cs.summarize(recs), SLO)
    assert "quality regression" in v["failures"] and not v["passes"]


def test_sparse_traffic_shows_why_the_cache_arm_needs_measuring():
    w = cf.make_workload(5, 100, mean_gap_s=2000.0)       # gaps far longer than the 300 s TTL
    r = cs.study(w, lambda: cf.FakeLLM(1), SLO, {"cache": cs.Arm(cache=True)})
    assert r["arms"]["cache"]["summary"]["cache_hit_rate"] < 0.3
    assert r["arms"]["cache"]["verdict"]["warnings"]
    assert r["arms"]["cache"]["summary"]["cost_per_request_usd"] > r["baseline"]["cost_per_request_usd"]


# ---- review fixes (R-lanesb-22, 23, 24) -----------------------------------------------------------
def test_an_empty_workload_is_a_clear_error_not_a_zero_division():
    with pytest.raises(ValueError, match="empty workload"):
        cs.study([], lambda: cf.FakeLLM(1), SLO, ARMS)


def test_the_one_seed_winner_changes_with_the_seed_so_the_study_reports_pass_shares():
    # Over 40 seeds on the provided fakes: `all` wins 37 times and `cache` 3 times, because `all` trips a latency
    # bar on noise in about 7 percent of seeds. One seed's recommendation is a candidate, not a finding.
    r = cs.study_over_seeds(lambda sd: cf.make_workload(sd, 400), lambda sd: (lambda: cf.FakeLLM(sd)), range(40), SLO, ARMS)
    assert r["seeds"] == 40 and set(r["arms"]) == set(ARMS)
    assert r["arms"]["batch"]["pass_share"] == 0.0          # a 10 percent saving never reaches the cost bar
    assert r["arms"]["cache"]["pass_share"] == 1.0 and 0.8 <= r["arms"]["all"]["pass_share"] < 1.0
    assert r["recommendation"] == "all" and r["stable"] is False and set(r["winners_by_seed"]) == {"all", "cache"}


def test_a_single_study_says_it_is_one_sample():
    r = cs.study(cf.make_workload(7, 50), lambda: cf.FakeLLM(1), SLO, ARMS)
    assert "single sample" in r["note"]


@pytest.mark.parametrize("kw", [dict(seeds=[]), dict(min_pass_share=float("nan")), dict(min_pass_share=0), dict(min_pass_share=True)])
def test_study_over_seeds_validates_its_inputs(kw):
    args = dict(seeds=[1], min_pass_share=0.8)
    args.update(kw)
    with pytest.raises(ValueError):
        cs.study_over_seeds(lambda sd: cf.make_workload(sd, 20), lambda sd: (lambda: cf.FakeLLM(sd)), args["seeds"], SLO, ARMS,
                            min_pass_share=args["min_pass_share"])


def test_the_cache_assumptions_are_stated_in_the_docstring():
    doc = cs.simulate.__doc__
    assert "finished before the next one arrives" in doc and "share one prefix" in doc
