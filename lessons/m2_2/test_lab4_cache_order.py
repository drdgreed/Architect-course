"""Lab 4 acceptance tests: cache-friendly request assembly (offline).

Rules checked (Anthropic prompt caching page): prefix order is tools, system, messages; a hit needs an
exact match of everything up to the breakpoint; at most 4 explicit breakpoints; usage fields are
cache_creation_input_tokens, cache_read_input_tokens and input_tokens.
"""
import json
from types import SimpleNamespace as NS

import pytest

pb = pytest.importorskip("prompt_builder", reason="prompt_builder.py not found in LAB_DIR")

TOOLS = [{"name": "search", "description": "s", "input_schema": {"type": "object"}},
         {"name": "lookup", "description": "l", "input_schema": {"type": "object"}}]
SYSTEM = "You are the COC support agent. Follow the refund policy."


def build(**over):
    kw = dict(model="m", static_system=SYSTEM, tools=TOOLS, dynamic_context="Customer facts: likes phone calls",
              history=[], user_text="Where is my order?")
    kw.update(over)
    return pb.build_request(**kw)


def prefix(req):
    return json.dumps([req["tools"], req["system"]], sort_keys=True)


def test_prefix_is_identical_when_only_volatile_content_changes():
    a = build()
    b = build(dynamic_context="Customer facts: prefers email, premium tier", user_text="Cancel it")
    assert prefix(a) == prefix(b)


def test_prefix_is_identical_regardless_of_tool_order():
    assert prefix(build(tools=TOOLS)) == prefix(build(tools=list(reversed(TOOLS))))


def test_changing_a_tool_changes_the_prefix():
    changed = [dict(TOOLS[0], description="different"), TOOLS[1]]
    assert prefix(build()) != prefix(build(tools=changed))


def test_volatile_content_is_not_in_the_system_block():
    req = build()
    assert "phone calls" not in json.dumps(req["system"]) and "phone calls" not in json.dumps(req["tools"])
    last = req["messages"][-1]["content"]
    assert any("phone calls" in b["text"] for b in last) and last[-1]["text"] == "Where is my order?"


def test_a_breakpoint_marks_the_end_of_the_stable_system_block():
    req = build()
    assert req["system"][-1]["cache_control"] == {"type": "ephemeral"}


def test_dates_in_the_system_prompt_are_refused():
    with pytest.raises(ValueError):
        build(static_system="Today is 2026-12-09. " + SYSTEM)


def test_history_breakpoint_is_optional_and_the_total_never_exceeds_four():
    hist = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    assert pb.count_breakpoints(build(history=hist)) == 1
    with_hist = build(history=hist, cache_history=True)
    assert pb.count_breakpoints(with_hist) == 2
    assert with_hist["messages"][1]["content"][-1]["cache_control"] == {"type": "ephemeral"}


def test_building_does_not_mutate_the_callers_inputs():
    hist = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    tools = json.loads(json.dumps(TOOLS))
    build(history=hist, tools=tools, cache_history=True)
    assert hist[1]["content"] == "hello" and tools == TOOLS


def test_cache_report_from_dict_and_object():
    r = pb.cache_report({"cache_read_input_tokens": 900, "cache_creation_input_tokens": 0, "input_tokens": 100})
    assert r["total_input"] == 1000 and r["hit_ratio"] == pytest.approx(0.9)
    r2 = pb.cache_report(NS(cache_read_input_tokens=None, cache_creation_input_tokens=2000, input_tokens=50))
    assert r2["cache_read"] == 0 and r2["cache_written"] == 2000 and r2["hit_ratio"] == 0
    assert pb.cache_report({})["hit_ratio"] == 0
