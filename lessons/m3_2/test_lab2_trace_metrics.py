# Acceptance tests for M3.2 Lab 2: what to measure, from spans.
import pytest

from fixtures import healthy_run, incident_run
from trace_metrics import percentile, per_request, summarize, tool_error_rate


def test_percentile_nearest_rank():
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 50) == 5
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    with pytest.raises(ValueError):
        percentile([], 50)


def test_one_row_per_interaction_with_summed_cost_and_latency():
    rows = per_request(healthy_run("a", cost=0.01) + incident_run())
    assert len(rows) == 2
    inc = [r for r in rows if r["trace_id"] == "inc"][0]
    assert inc["latency_ms"] == pytest.approx(60000)
    assert inc["cost_usd_estimate"] == pytest.approx(0.02 + 0.40 + 0.38)
    assert inc["tool_errors"] == 1


def test_summary_over_fifty_runs_reports_p50_p95_and_labels_cost_as_estimate():
    spans = []
    for i in range(50):
        spans += healthy_run("r%d" % i, cost=0.01 + i * 0.001, dur=1000 + i * 100)
    s = summarize(per_request(spans))
    assert s["n"] == 50
    assert s["latency_p95_ms"] > s["latency_p50_ms"]
    assert s["cost_p95_usd"] == pytest.approx(0.01 + 47 * 0.001)  # 95th of 50 = 48th value
    assert s["cost_is_estimate"] is True


def test_tool_error_rate_counts_tool_spans_only():
    assert tool_error_rate(incident_run()) == pytest.approx(1 / 3)
    assert tool_error_rate([]) == 0.0


def test_attribute_names_are_configurable_because_exports_differ():
    spans = healthy_run("a")
    for s in spans:
        if "cost_usd" in s["attributes"]:
            s["attributes"]["cost"] = s["attributes"].pop("cost_usd")
    rows = per_request(spans, attr={"cost": "cost", "input": "input_tokens", "output": "output_tokens"})
    assert rows[0]["cost_usd_estimate"] == pytest.approx(0.01)
