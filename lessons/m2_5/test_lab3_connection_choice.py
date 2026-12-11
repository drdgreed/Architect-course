# lessons/m2_5/test_lab3_connection_choice.py: learners run these, they do not write them.
import pytest

from connection_choice import select_connection


def req(**kw):
    base = dict(peer_is_agent=False, shared_across_agents=False, has_direct_api_or_cli=True,
                latency_budget_ms=2000, stateful=False, tool_count=3, untrusted_output=False)
    base.update(kw)
    return base


def test_a_peer_agent_is_a_handoff_not_a_tool():
    assert select_connection(req(peer_is_agent=True, stateful=True))["mechanism"] == "agent_handoff"


def test_a_capability_many_agents_share_is_mcp():
    assert select_connection(req(shared_across_agents=True))["mechanism"] == "mcp"


def test_one_agent_with_a_cli_uses_the_cli():
    assert select_connection(req())["mechanism"] == "direct_api_or_cli"


def test_a_tight_latency_budget_prefers_a_direct_call():
    out = select_connection(req(shared_across_agents=True, latency_budget_ms=150))
    assert out["mechanism"] == "direct_api_or_cli"
    assert any("latency" in r for r in out["reasons"])


def test_nothing_to_call_directly_falls_back_to_mcp():
    assert select_connection(req(has_direct_api_or_cli=False))["mechanism"] == "mcp"


def test_many_tools_load_progressively_few_load_upfront():
    assert select_connection(req(tool_count=40))["context_loading"] == "progressive"
    assert select_connection(req(tool_count=3))["context_loading"] == "upfront"


def test_untrusted_output_adds_a_review_note():
    out = select_connection(req(untrusted_output=True))
    assert any("untrusted" in r for r in out["reasons"])


def test_missing_field_is_rejected():
    r = req()
    del r["stateful"]
    with pytest.raises(ValueError):
        select_connection(r)
