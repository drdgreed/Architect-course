"""Acceptance tests, M3.8 Lab 2. Offline."""
import pytest

import runtime_selector as r


def test_default_is_the_agent_sdk():
    assert r.select_runtime("claude_api")["choice"] == "agent_sdk"


def test_custom_loop_requirement_means_messages_api():
    assert r.select_runtime("claude_api", needs_custom_loop=True)["choice"] == "messages_loop"


def test_long_async_work_with_a_small_ops_team_prefers_managed_agents():
    assert r.select_runtime("claude_api", long_running_async=True, ops_capacity="low")["choice"] == "managed_agents"


def test_zdr_excludes_managed_agents_even_when_ops_is_low():
    res = r.select_runtime("claude_api", zdr=True, long_running_async=True, ops_capacity="low")
    assert res["choice"] == "agent_sdk" and "managed_agents" in res["excluded"]
    assert "ZDR" in res["excluded"]["managed_agents"]


def test_foundry_has_no_managed_agents():
    res = r.select_runtime("foundry", long_running_async=True, ops_capacity="low")
    assert res["choice"] != "managed_agents"
    assert "surface" in res["excluded"]["managed_agents"]


def test_bedrock_offers_managed_agents():
    assert r.select_runtime("bedrock", long_running_async=True, ops_capacity="low")["choice"] == "managed_agents"


def test_data_custody_requirement_excludes_managed_agents():
    res = r.select_runtime("claude_api", data_custody_in_house=True, long_running_async=True, ops_capacity="low")
    assert "managed_agents" in res["excluded"]


def test_every_result_states_the_trade_off_accepted():
    for kw in ({}, {"needs_custom_loop": True}, {"long_running_async": True, "ops_capacity": "low"}):
        assert len(r.select_runtime("claude_api", **kw)["tradeoff"]) > 30


def test_bad_ops_capacity_rejected():
    with pytest.raises(ValueError):
        r.select_runtime("claude_api", ops_capacity="medium")
