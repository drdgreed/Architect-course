"""Acceptance tests, M3.8 Lab 4. A fake client stands in for the API: no key, no spend.
Passing these does NOT prove the real API accepts your calls. The optional live run does."""
from types import SimpleNamespace as NS

import pytest

import ma_session as m
from fakes import FakeClient


def get(client, name):
    return next(c for c in client.calls if c[0] == name)[1]


def test_happy_path_returns_text_and_counts_tools():
    c = FakeClient()
    out = m.run_session(c, "say hi")
    assert out["text"] == "done" and out["tool_calls"] == 1 and out["stop_reason"] == "end_turn"


def test_session_is_created_with_a_hard_budget():
    c = FakeClient()
    m.run_session(c, "x", budget_cents=25)
    s = get(c, "sessions.create")
    assert s["budget"] == {"type": "limit", "max_list_cost": {"amount": "25", "currency": "USD"}}


def test_budget_amount_is_a_string_of_whole_cents():
    c = FakeClient()
    m.run_session(c, "x")
    amt = get(c, "sessions.create")["budget"]["max_list_cost"]["amount"]
    assert isinstance(amt, str) and amt.isdigit() and not amt.startswith("0")


@pytest.mark.parametrize("bad", [0, -5, 51, 500])
def test_budget_above_the_lab_cap_or_nonpositive_is_refused(bad):
    with pytest.raises(ValueError):
        m.run_session(FakeClient(), "x", budget_cents=bad)


def test_default_model_is_the_smallest_tier():
    c = FakeClient()
    m.run_session(c, "x")
    assert get(c, "agents.create")["model"] == "claude-haiku-5-5"


def test_tools_are_the_minimum_set_with_web_off():
    c = FakeClient()
    m.run_session(c, "x")
    tools = get(c, "agents.create")["tools"]
    assert tools[0]["type"] == "agent_toolset_20260401"
    disabled = {x["name"] for x in tools[0]["configs"] if x["enabled"] is False}
    assert {"web_search", "web_fetch"} <= disabled


def test_environment_is_cloud_with_limited_networking():
    c = FakeClient()
    m.run_session(c, "x")
    cfg = get(c, "environments.create")["config"]
    assert cfg["type"] == "cloud" and cfg["networking"]["type"] == "limited"


def test_stream_is_opened_before_the_message_is_sent():
    c = FakeClient()
    m.run_session(c, "x")
    n = c.names()
    assert n.index("events.stream") < n.index("events.send")


def test_session_is_deleted_and_agent_archived_even_on_error():
    class Boom(FakeClient):
        pass
    c = Boom(events=[NS(type="agent.message", content=[NS(type="text", text="a")])] * 3)
    out = m.run_session(c, "x", max_events=2)
    assert out["stop_reason"] == "max_events"
    n = c.names()
    assert "sessions.delete" in n and "agents.archive" in n


def test_runaway_stream_is_interrupted():
    c = FakeClient(events=[NS(type="agent.tool_use", name="bash")] * 10)
    m.run_session(c, "x", max_events=3)
    sends = [x for x in c.calls if x[0] == "events.send"]
    assert any(e["type"] == "user.interrupt" for s in sends for e in s[2])


def test_no_real_client_or_key_in_the_module():
    import inspect
    src = inspect.getsource(m)
    assert "sk-ant-" not in src
