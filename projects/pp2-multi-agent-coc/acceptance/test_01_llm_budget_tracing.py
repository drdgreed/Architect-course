"""R9 and R7: the model wrapper, turn and spend caps, tracing."""
import sys
from types import SimpleNamespace as NS

import pytest

from fakes import FakeClient


def test_wrapper_uses_the_small_model_for_routing_and_the_main_model_otherwise(monkeypatch):
    from app.llm import AnthropicLLM

    monkeypatch.delenv("COC_MODEL", raising=False)
    monkeypatch.delenv("COC_MODEL_SMALL", raising=False)
    client = FakeClient("hello")
    llm = AnthropicLLM(client=client, model="main-x", small_model="small-x")
    assert llm.complete(role="route", system="s", prompt="p").model == "small-x"
    assert llm.complete(role="plan", system="s", prompt="p").model == "main-x"
    assert [c["model"] for c in client.calls] == ["small-x", "main-x"]


def test_wrapper_maps_text_and_usage_and_ignores_non_text_blocks():
    from app.llm import AnthropicLLM

    client = FakeClient()
    client._reply = NS(content=[NS(type="text", text="a"), NS(type="tool_use", name="x"), NS(type="text", text="b")],
                       usage=NS(input_tokens=5, output_tokens=3))
    out = AnthropicLLM(client=client, model="m", small_model="s").complete(role="answer", system="sys", prompt="hi", max_tokens=77)
    assert (out.text, out.input_tokens, out.output_tokens) == ("ab", 5, 3)
    sent = client.calls[0]
    assert sent["max_tokens"] == 77 and sent["system"] == "sys"
    assert sent["messages"] == [{"role": "user", "content": "hi"}]


def test_wrapper_rejects_an_unknown_role():
    from app.llm import AnthropicLLM

    with pytest.raises(ValueError):
        AnthropicLLM(client=FakeClient(), model="m", small_model="s").complete(role="chat", system="", prompt="")


def test_wrapper_can_be_built_without_the_sdk_or_a_key(monkeypatch):
    monkeypatch.setitem(sys.modules, "anthropic", None)  # an import would now fail
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from app.llm import AnthropicLLM

    AnthropicLLM()  # must not import the SDK or touch the network at construction


def test_turn_cap_stops_the_third_turn():
    from app.budget import Budget, CapExceeded, TurnCapExceeded

    b = Budget(max_turns=2, max_usd=1.0)
    b.start_turn()
    b.start_turn()
    with pytest.raises(TurnCapExceeded) as e:
        b.start_turn()
    assert isinstance(e.value, CapExceeded)


def test_spend_cap_trips_when_cumulative_cost_passes_the_limit():
    from app.budget import Budget, SpendCapExceeded

    b = Budget(max_turns=10, max_usd=1.5, prices={"m": (1.0, 2.0)})
    assert b.charge(NS(model="m", input_tokens=1_000_000, output_tokens=0)) == pytest.approx(1.0)
    with pytest.raises(SpendCapExceeded):
        b.charge(NS(model="m", input_tokens=0, output_tokens=500_000))  # 1.0 + 1.0 > 1.5
    assert b.spent_usd == pytest.approx(2.0)


def test_unknown_model_is_priced_at_the_highest_known_rate():
    from app.budget import estimate_cost

    prices = {"a": (1.0, 2.0), "b": (3.0, 4.0)}
    assert estimate_cost("mystery", 1_000_000, 0, prices) == pytest.approx(3.0)
    assert estimate_cost("a", 0, 1_000_000, prices) == pytest.approx(2.0)


def test_budget_rejects_nonsense_limits():
    from app.budget import Budget

    for args in ((0, 1.0), (3, 0), (3, -1.0)):
        with pytest.raises(ValueError):
            Budget(*args)


def test_spans_nest_share_a_trace_id_and_record_timing():
    from app.tracing import Tracer

    ticks = iter(range(100))
    t = Tracer(clock=lambda: next(ticks))
    with t.span("outer", customer="C-1"):
        with t.span("inner"):
            pass
    inner, outer = t.spans  # a span is recorded when it finishes
    assert inner["name"] == "inner" and outer["name"] == "outer"
    assert inner["parent_id"] == outer["span_id"] and outer["parent_id"] is None
    assert inner["trace_id"] == outer["trace_id"] == t.trace_id
    assert outer["attrs"]["customer"] == "C-1"
    assert outer["end"] > outer["start"]


def test_a_failing_span_is_marked_error_and_the_exception_still_propagates():
    from app.tracing import Tracer

    t = Tracer()
    with pytest.raises(KeyError):
        with t.span("boom"):
            raise KeyError("x")
    assert t.spans[0]["status"] == "error" and "KeyError" in t.spans[0]["attrs"]["error"]


def test_sink_receives_every_finished_span():
    from app.tracing import Tracer

    seen = []
    t = Tracer(sink=seen.append)
    with t.span("a"):
        pass
    with t.span("b"):
        pass
    assert [s["name"] for s in seen] == ["a", "b"]
