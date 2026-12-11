# Acceptance tests for M3.2 Lab 4: alerts and quality drift.
import pytest

from alerts import evaluate_alerts, quality_drift

RULES = {"cost_p95_usd": {"warn": 0.5, "page": 1.0}, "latency_p95_ms": {"warn": 20000, "page": 45000}}


def test_no_alert_below_warn():
    assert evaluate_alerts({"cost_p95_usd": 0.1, "latency_p95_ms": 3000}, RULES) == []


def test_warn_and_page_levels():
    a = evaluate_alerts({"cost_p95_usd": 0.7, "latency_p95_ms": 50000}, RULES)
    assert {(x["metric"], x["level"]) for x in a} == {("cost_p95_usd", "warn"), ("latency_p95_ms", "page")}


def test_a_missing_metric_pages_because_silence_is_a_failure():
    a = evaluate_alerts({"cost_p95_usd": 0.1}, RULES)
    assert a == [{"metric": "latency_p95_ms", "level": "page", "reason": "metric missing"}]


def test_drift_detected_on_a_sustained_drop():
    scores = [0.9, 0.91, 0.89, 0.9, 0.92, 0.84, 0.83, 0.85, 0.82, 0.84]
    r = quality_drift(scores)
    assert r["drifting"] is True and r["prior"] - r["recent"] == pytest.approx(0.068, abs=1e-3)


def test_noise_is_not_drift_and_short_series_say_so():
    assert quality_drift([0.9, 0.88, 0.91, 0.9, 0.89, 0.9, 0.89, 0.91, 0.9, 0.88])["drifting"] is False
    assert quality_drift([0.9, 0.5])["reason"] == "not enough data"
