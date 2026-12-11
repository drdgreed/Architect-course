# Regression tests for the code-review findings on M3.2 (R-M2M3A-37 to 39).
import signal

import pytest

from alerts import evaluate_alerts, quality_drift
from fixtures import incident_run, span
from otel_config import build_sdk_env, validate_env
from trace_metrics import per_request, summarize
from trace_triage import failing_tools, most_expensive_span, path_to, subagent_cost_share

RULES = {"cost": {"warn": 1.0, "page": 2.0}}


class Timeout(Exception):
    pass


@pytest.fixture
def two_second_alarm():
    def boom(*_):
        raise Timeout()
    old = signal.signal(signal.SIGALRM, boom)
    signal.alarm(2)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, old)


def self_parent_spans():
    return [span("t", "i", None, "claude_code.interaction", 0, 100),
            span("t", "x", "x", "claude_code.llm_request", 0, 10, cost_usd=0.1, input_tokens=1, output_tokens=1)]


# --- R-M2M3A-37 --------------------------------------------------------------------------------
def test_a_self_parent_span_does_not_hang_the_helpers(two_second_alarm):
    spans = self_parent_spans()
    per_request(spans)
    path_to(spans, "x")
    failing_tools(spans)
    most_expensive_span(spans)
    subagent_cost_share(spans)


def test_a_two_span_cycle_does_not_hang(two_second_alarm):
    spans = [span("t", "a", "b", "claude_code.llm_request", 0, 1, cost_usd=0.1),
             span("t", "b", "a", "claude_code.tool", 0, 1, status="error", tool_name="Bash")]
    per_request(spans)
    assert path_to(spans, "a")


def test_two_traces_with_colliding_span_ids_give_two_rows():
    second = [dict(s, trace_id="inc2") for s in incident_run()]  # same span ids, different trace
    rows = per_request(incident_run() + second)
    assert len(rows) == 2 and {r["trace_id"] for r in rows} == {"inc", "inc2"}


def test_triage_paths_stay_inside_their_own_trace():
    a = [span("t1", "i", None, "claude_code.interaction", 0, 10), span("t1", "c", "i", "claude_code.tool", 0, 1, tool_name="A")]
    b = [span("t2", "i", None, "other.root", 0, 10), span("t2", "c", "i", "claude_code.tool", 0, 1, status="error", tool_name="B")]
    assert failing_tools(a + b)[0]["path"] == ["other.root", "claude_code.tool"]


# --- R-M2M3A-38 --------------------------------------------------------------------------------
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), "5", None, True])
def test_a_non_numeric_metric_pages_instead_of_staying_silent(bad):
    out = evaluate_alerts({"cost": bad}, RULES)
    assert out == [{"metric": "cost", "level": "page", "reason": "not a number"}]


def test_a_drop_of_exactly_the_threshold_is_drift():
    assert quality_drift([0.6] * 5 + [0.55] * 5, 5, 0.05)["drifting"] is True


def test_window_zero_and_nan_scores_are_rejected():
    with pytest.raises(ValueError):
        quality_drift([0.5] * 10, window=0)
    with pytest.raises(ValueError):
        quality_drift([0.5] * 9 + [float("nan")])


def test_an_idle_window_summarises_to_zero_requests():
    s = summarize([])
    assert s["n"] == 0 and s["latency_p95_ms"] is None


# --- R-M2M3A-39 --------------------------------------------------------------------------------
def test_a_console_exporter_hidden_in_a_list_is_flagged():
    env = build_sdk_env("http://x", "svc")
    env["OTEL_METRICS_EXPORTER"] = "otlp,console"
    assert any("stdout" in p for p in validate_env(env))


@pytest.mark.parametrize("val,flagged", [("0", False), ("false", False), ("", False), ("1", True), ("true", True)])
def test_content_flags_are_parsed_not_just_truthy(val, flagged):
    env = build_sdk_env("http://x", "svc")
    env["OTEL_LOG_USER_PROMPTS"] = val
    assert any("OTEL_LOG_USER_PROMPTS" in p for p in validate_env(env)) is flagged


@pytest.mark.parametrize("key", ["a=b,env", "a b", "a,b", ""])
def test_resource_attribute_keys_cannot_inject_attributes(key):
    with pytest.raises(ValueError):
        build_sdk_env("http://x", "svc", resource_attrs={key: "prod"})
