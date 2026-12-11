# Acceptance tests for CU-0.2 micro-exercise: summarize_stream. Offline: events come from fixtures/.
import json
import os

import pytest
from stream_summary import StreamError, TruncatedStream, summarize_stream

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(HERE, "fixtures", name + ".json")) as fh:
        return json.load(fh)


def test_text_is_joined_from_text_deltas_only():
    r = summarize_stream(load("stream_ok"))
    assert r["text"] == "Yes, approve the refund."


def test_thinking_and_signature_deltas_are_left_out():
    assert "inside window" not in summarize_stream(load("stream_ok"))["text"]
    assert "sig-fixture" not in summarize_stream(load("stream_ok"))["text"]


def test_stop_reason_comes_from_message_delta_not_message_start():
    assert summarize_stream(load("stream_ok"))["stop_reason"] == "end_turn"


def test_usage_is_cumulative_so_last_value_wins():
    r = summarize_stream(load("stream_ok"))
    assert r["input_tokens"] == 62
    assert r["output_tokens"] == 41  # a sum of 18 + 41 (or 1 + 18 + 41) would be wrong


def test_cost_uses_per_million_prices():
    r = summarize_stream(load("stream_ok"), input_per_mtok=0.10, output_per_mtok=0.50)
    assert r["cost"] == pytest.approx((62 * 0.10 + 41 * 0.50) / 1_000_000)


def test_output_costs_more_per_token_than_input():
    cheap = summarize_stream(load("stream_ok"), input_per_mtok=1, output_per_mtok=1)["cost"]
    dear = summarize_stream(load("stream_ok"), input_per_mtok=1, output_per_mtok=5)["cost"]
    assert dear > cheap


def test_unknown_event_types_are_ignored():
    r = summarize_stream(load("stream_unknown_event"))
    assert r["text"] == "Hi" and r["output_tokens"] == 3


def test_max_tokens_raises_truncated_even_with_no_text():
    with pytest.raises(TruncatedStream, match="truncated"):
        summarize_stream(load("stream_truncated"))


def test_error_event_raises_stream_error_with_its_type():
    with pytest.raises(StreamError, match="overloaded_error"):
        summarize_stream(load("stream_error"))


def test_stream_cut_off_before_message_stop_raises():
    with pytest.raises(StreamError, match="message_stop"):
        summarize_stream(load("stream_cut_off"))


def test_context_window_stop_is_also_truncation():
    events = load("stream_ok")
    for ev in events:
        if ev["type"] == "message_delta":
            ev["delta"]["stop_reason"] = "model_context_window_exceeded"
    with pytest.raises(TruncatedStream):
        summarize_stream(events)


def test_input_is_not_modified():
    events = load("stream_ok")
    before = json.dumps(events)
    summarize_stream(events)
    assert json.dumps(events) == before


def test_matches_m0_1_estimate_cost_when_the_course_is_present():
    """Cross-check with the Core lesson's helper; skipped if the lesson folder is not next to this pack."""
    import importlib.util
    path = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "m0_1", "reference", "llm_basics.py"))
    if not os.path.exists(path):
        pytest.skip("lessons/m0_1 not found")
    spec = importlib.util.spec_from_file_location("llm_basics_core", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    r = summarize_stream(load("stream_ok"))
    assert r["cost"] == pytest.approx(mod.estimate_cost(62, 41, 0.10, 0.50))


# R2-lanes-a-20: a truncated or cut-off stream carries what it cost; cache tokens are counted and flagged.
def test_a_truncated_stream_carries_its_partial_summary_and_cost():
    with pytest.raises(TruncatedStream) as info:
        summarize_stream(load("stream_truncated"))
    assert info.value.summary["output_tokens"] > 0 and info.value.summary["cost"] > 0
    with pytest.raises(StreamError) as cut:
        summarize_stream(load("stream_cut_off"))
    assert cut.value.summary is not None


def test_cache_tokens_are_reported_and_mark_the_cost_as_a_floor():
    events = load("stream_ok")
    for ev in events:
        if ev["type"] == "message_start":
            ev["message"]["usage"]["cache_read_input_tokens"] = 500
    r = summarize_stream(events)
    assert r["cache_read_tokens"] == 500 and r["cost_is_floor"] is True
    assert summarize_stream(load("stream_ok"))["cost_is_floor"] is False
