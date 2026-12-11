"""Acceptance tests, M3.7 Lab 4. Uses the FA-3.7 profile."""
import slo_gate as g

BASE = {"cost_per_request_usd": 0.028, "p95_ms": 12000, "eval_score": 0.84}


def opt(**kw):
    o = {"cost_per_request_usd": 0.009, "p95_ms": 6500, "eval_score": 0.83, "cache_hit_rate": 0.6}
    o.update(kw)
    return o


def test_good_optimization_passes_and_reports_deltas():
    res = g.compare(BASE, opt(), uses_cache=True)
    assert res["passes"] is True
    assert res["deltas"]["cost_delta_pct"] == -67.9
    assert res["deltas"]["score_delta"] == -0.01


def test_quality_drop_over_two_points_fails():
    res = g.compare(BASE, opt(eval_score=0.81))
    assert "quality regression" in res["failures"]


def test_exactly_two_points_is_allowed():
    assert "quality regression" not in g.compare(BASE, opt(eval_score=0.82))["failures"]


def test_latency_increase_over_twenty_percent_fails():
    res = g.compare({**BASE, "p95_ms": 4000}, opt(p95_ms=5000))
    assert "latency regression" in res["failures"]


def test_slo_ceilings_are_enforced():
    res = g.compare(BASE, opt(cost_per_request_usd=0.02, p95_ms=9000, eval_score=0.79))
    assert {"cost over SLO", "latency over SLO", "quality under SLO"} <= set(res["failures"])


def test_low_hit_rate_warns_only_when_a_cache_is_used():
    assert g.compare(BASE, opt(cache_hit_rate=0.1), uses_cache=True)["warnings"]
    assert not g.compare(BASE, opt(cache_hit_rate=0.1), uses_cache=False)["warnings"]


def test_unoptimized_baseline_fails_the_slo():
    res = g.compare(BASE, BASE)
    assert res["passes"] is False


# R2-m3b-05
def test_nan_report_raises_instead_of_passing():
    import pytest
    nan = float("nan")
    good = {"cost_per_request_usd": 0.01, "p95_ms": 5000, "eval_score": 0.9}
    for k in good:
        with pytest.raises(ValueError):
            g.compare(BASE, dict(good, **{k: nan}))
        with pytest.raises(ValueError):
            g.compare(dict(BASE, **{k: nan}), good)
    with pytest.raises(ValueError):
        g.compare(BASE, {"cost_per_request_usd": 0.01, "p95_ms": 5000})          # missing key


def test_a_cost_increase_fails_even_under_the_slo():
    base = {"cost_per_request_usd": 0.01, "p95_ms": 5000, "eval_score": 0.9}
    worse = dict(base, cost_per_request_usd=0.0149)
    r = g.compare(base, worse)
    assert not r["passes"] and "cost regression" in r["failures"]
    assert g.compare(base, worse, allow_cost_increase=True)["passes"]
    assert g.compare(base, dict(base, cost_per_request_usd=0.005))["passes"]       # control
