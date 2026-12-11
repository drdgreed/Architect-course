"""Performance monitoring (MLO-6): spans, per-request metrics, alerts, drift, dashboard."""
import json

import pytest

from coc_platform import metrics
from coc_platform.executor import Request
from coc_platform.reliability import SimulatedCrash
from coc_platform.tracing import Tracer


def test_spans_nest_and_share_a_trace():
    ticks = iter(range(0, 1000, 10))
    t = Tracer(lambda: next(ticks))
    with t.span("coc.request") as root:
        with t.span("coc.llm", **{"gen_ai.request.model": "m"}):
            pass
        with t.span("coc.tool"):
            pass
    by = {s["name"]: s for s in t.spans}
    assert by["coc.request"]["parent_span_id"] is None
    assert by["coc.llm"]["parent_span_id"] == by["coc.request"]["span_id"] == by["coc.tool"]["parent_span_id"]
    assert len({s["trace_id"] for s in t.spans}) == 1
    assert all(s["end_ns"] > s["start_ns"] for s in t.spans)
    with t.span("coc.request"):
        pass
    assert t.spans[-1]["trace_id"] != by["coc.request"]["trace_id"]  # a new root starts a new trace


def test_a_failing_or_killed_span_still_closes_marked_as_error():
    t = Tracer()
    with pytest.raises(ValueError):
        with t.span("a"):
            raise ValueError("boom")
    with pytest.raises(SimulatedCrash):
        with t.span("b"):
            raise SimulatedCrash("kill")
    assert [s["status"] for s in t.spans] == ["error", "error"] and all(s["end_ns"] is not None for s in t.spans)


def test_tracer_writes_json_lines_when_given_a_sink(tmp_path):
    path = str(tmp_path / "spans.jsonl")
    t = Tracer(sink=path)
    with t.span("x", k=1):
        pass
    assert json.loads(open(path).read().splitlines()[0])["attributes"]["k"] == 1


def test_every_llm_tool_and_handoff_is_a_span(make):
    platform, server, model = make()
    out = platform.handle(Request("o1", "cust-0002", "Where is my order ORD-2002?"))
    spans = [s for s in platform.tracer.spans if s["trace_id"] == out.trace_id]
    names = [s["name"] for s in spans]
    assert names.count("coc.llm") == 3 and names.count("coc.tool") == 1 and "coc.handoff" in names
    for s in (x for x in spans if x["name"] == "coc.llm"):
        a = s["attributes"]
        assert a["gen_ai.request.model"].startswith("claude-")
        assert a["gen_ai.usage.input_tokens"] > 0 and a["gen_ai.usage.output_tokens"] > 0 and a["coc.cost_usd"] > 0
        assert a["coc.role"] in ("planner", "comms", "critic")
    assert [s for s in spans if s["name"] == "coc.tool"][0]["attributes"]["coc.tool"] == "get_order"
    root = [s for s in spans if s["name"] == "coc.request"][0]
    assert root["attributes"]["coc.status"] == "resolved"


def test_per_request_rows_match_the_outcome(make):
    platform, server, model = make()
    a = platform.handle(Request("o2", "cust-0002", "Where is my order ORD-2002?"))
    b = platform.handle(Request("o3", "cust-0001", "Where is my order ORD-9999?"))
    assert b.status == "escalated"
    rows = {r["request_id"]: r for r in metrics.per_request(platform.tracer.spans)}
    assert rows["o2"]["cost_usd"] == pytest.approx(a.cost_usd)
    assert rows["o2"]["latency_ms"] > 0 and rows["o2"]["tokens"] > 0
    assert rows["o3"]["escalated"] is True and rows["o2"]["escalated"] is False


def test_business_refusals_do_not_count_as_tool_errors_but_outages_do(make):
    platform, server, _ = make()
    platform.handle(Request("e1", "cust-0001", "Where is my order ORD-9999?"))  # not found: a refusal, not an outage
    rows = metrics.per_request(platform.tracer.spans)
    assert metrics.summarize(rows)["error_rate"] == 0.0
    server.fail_always.add("get_order")
    platform.handle(Request("e2", "cust-0002", "Where is my order ORD-2002?"))
    assert metrics.summarize(metrics.per_request(platform.tracer.spans))["error_rate"] > 0


def test_percentile_is_nearest_rank():
    v = list(range(1, 101))
    assert metrics.percentile(v, 50) == 50 and metrics.percentile(v, 95) == 95 and metrics.percentile([7], 95) == 7
    with pytest.raises(ValueError):
        metrics.percentile([], 50)


def test_summary_has_the_required_numbers(make):
    platform, server, _ = make()
    for i in range(10):
        platform.handle(Request("s%d" % i, "cust-0002", "Where is my order ORD-2002?"))
    m = metrics.summarize(metrics.per_request(platform.tracer.spans))
    for k in ("latency_p50_ms", "latency_p95_ms", "cost_per_request_usd", "error_rate", "escalation_rate", "cache_hit_rate"):
        assert k in m
    assert m["n"] == 10 and m["latency_p95_ms"] >= m["latency_p50_ms"]


def test_at_least_two_alert_rules_with_two_levels():
    rules = metrics.DEFAULT_ALERT_RULES
    assert len(rules) >= 2 and all({"warn", "page"} <= set(v) and v["warn"] < v["page"] for v in rules.values())


def test_alerts_fire_at_the_right_level_and_missing_metrics_page():
    rules = {"latency_p95_ms": {"warn": 100, "page": 200}, "error_rate": {"warn": 0.1, "page": 0.3}}
    alerts = metrics.evaluate_alerts({"latency_p95_ms": 150, "error_rate": 0.5}, rules)
    assert {(a["metric"], a["level"]) for a in alerts} == {("latency_p95_ms", "warn"), ("error_rate", "page")}
    assert metrics.evaluate_alerts({"latency_p95_ms": 50, "error_rate": 0.0}, rules) == []
    missing = metrics.evaluate_alerts({"latency_p95_ms": 50}, rules)
    assert missing[0]["metric"] == "error_rate" and missing[0]["level"] == "page"  # silence must not look healthy


def test_quality_drift_detects_a_drop_and_needs_enough_data():
    assert metrics.quality_drift([0.9] * 3)["drifting"] is False
    assert metrics.quality_drift([0.92] * 5 + [0.80] * 5)["drifting"] is True
    assert metrics.quality_drift([0.92] * 5 + [0.91] * 5)["drifting"] is False
    assert metrics.quality_drift([0.80] * 5 + [0.92] * 5)["drifting"] is False  # an improvement is not drift


def test_dashboard_shows_cost_latency_errors_escalations_trend_and_alerts(make):
    platform, server, _ = make()
    for i in range(6):
        platform.handle(Request("d%d" % i, "cust-0001", "Where is my order ORD-9999?"))  # all escalate
    text = metrics.render_dashboard(platform.tracer.spans, [0.9, 0.9, 0.8])
    low = text.lower()
    for needle in ("cost per request", "p50", "p95", "error", "escalation", "eval"):
        assert needle in low, needle
    assert "ALERT" in text  # an all-escalated run must trip the escalation alert
    assert metrics.render_dashboard([]) == "no requests"
