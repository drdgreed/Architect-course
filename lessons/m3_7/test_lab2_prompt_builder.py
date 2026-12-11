"""Acceptance tests, M3.7 Lab 2. Checks the shape of a cache-friendly request. Nothing is sent."""
import pytest

import prompt_builder as pb

SYS = "You are the COC support agent. Follow the policy exactly. " * 20
CTX = "RETURN POLICY: items may be returned within 30 days of purchase. " * 60
TOOLS = [{"name": "lookup_order", "description": "Look up an order"},
         {"name": "search_kb", "description": "Search the knowledge base"}]


def build(**kw):
    args = dict(model="claude-sonnet-5-5", tools=TOOLS, system_static=SYS, context_static=CTX,
                user_dynamic="Where is order 1234?")
    args.update(kw)
    return pb.build_request(**args)


def test_breakpoint_sits_on_the_static_block():
    req, meta = build()
    assert meta["cacheable"] is True
    assert req["system"][0]["cache_control"] == {"type": "ephemeral"}


def test_dynamic_text_stays_out_of_the_cached_prefix():
    req, _ = build(user_dynamic="Customer Pat asks about order 99")
    assert "Pat" not in req["system"][0]["text"]
    assert req["messages"][0]["content"].startswith("Customer Pat")


def test_timestamp_in_static_content_is_rejected():
    with pytest.raises(ValueError):
        build(system_static=SYS + "\nCurrent time: 2026-12-09T10:15:00")


def test_uuid_in_static_content_is_rejected():
    with pytest.raises(ValueError):
        build(context_static=CTX + " id 123e4567-e89b-12d3-a456-426614174000")


def test_tools_are_sorted_so_the_prefix_is_stable():
    req1, _ = build(tools=list(reversed(TOOLS)))
    req2, _ = build(tools=TOOLS)
    assert req1["tools"] == req2["tools"]


def test_two_requests_share_an_identical_prefix():
    a, _ = build(user_dynamic="one")
    b, _ = build(user_dynamic="two")
    assert (a["tools"], a["system"]) == (b["tools"], b["system"])


def test_short_prefix_is_not_marked_for_caching():
    req, meta = build(system_static="Be brief.", context_static="Policy: 30 days.", tools=[])
    assert meta["cacheable"] is False and "cache_control" not in req["system"][0]


def test_minimum_depends_on_model():
    mid_sys, mid_ctx = "x " * 700, "y " * 700       # about 700 tokens: over 512, under 4096
    _, m1 = build(model="claude-haiku-4-5", system_static=mid_sys, context_static=mid_ctx, tools=[])
    _, m2 = build(model="claude-sonnet-5-5", system_static=mid_sys, context_static=mid_ctx, tools=[])
    assert m1["cacheable"] is False and m2["cacheable"] is True


def test_one_hour_ttl_form():
    req, _ = build(ttl="1h")
    assert req["system"][0]["cache_control"] == {"type": "ephemeral", "ttl": "1h"}


def test_bad_ttl_rejected():
    with pytest.raises(ValueError):
        build(ttl="2h")


def test_breakpoint_count_within_limit():
    _, meta = build()
    assert meta["breakpoints"] <= 4


# ---- review fix R-m3b-24: ttl is validated first, and breakpoints are counted
def test_a_bad_ttl_is_an_error_even_when_the_prefix_is_too_short_to_cache():
    with pytest.raises(ValueError):
        build(ttl="2h", system_static="short", context_static="short")
    with pytest.raises(ValueError):
        build(ttl="2h")


def test_breakpoints_are_counted_from_the_request():
    req, meta = build()
    assert meta["breakpoints"] == sum(1 for b in req["system"] if "cache_control" in b) == 1
    _, short = build(system_static="short", context_static="short")
    assert short["breakpoints"] == 0


# R2-m3b-13
def test_a_date_in_the_cached_prefix_is_refused():
    import pytest
    with pytest.raises(ValueError):
        pb.build_request("claude-sonnet-5-5", [], "Today's date is 2026-12-10. " + "x" * 3000, "ctx", "hi")
    with pytest.raises(ValueError):
        pb.build_request("claude-sonnet-5-5", [{"name": "t", "description": "run 2026-12-10"}], "x" * 3000, "ctx", "hi")
    req, meta = pb.build_request("claude-sonnet-5-5", [], "x" * 3000, "ctx", "today is 2026-12-10")   # user turn is fine
    assert meta["cacheable"]
