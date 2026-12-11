# lessons/m2_4/test_lab1_topology_cost.py: learners run these, they do not write them.
# Run from the directory that holds topology_cost.py:  pytest -q --tb=short
import pytest

from topology_cost import MULTIPLIERS, estimate_tokens, estimate_cost_usd, multi_agent_decision


def test_multipliers_follow_the_post():
    # Anthropic's post: agents ~4x chat tokens, multi-agent ~15x chat tokens.
    assert MULTIPLIERS == {"chat": 1.0, "single_agent": 4.0, "multi_agent": 15.0}


def test_estimate_tokens_scales_chat_baseline():
    assert estimate_tokens("single_agent", 10_000) == 40_000
    assert estimate_tokens("multi_agent", 10_000) == 150_000


def test_unknown_topology_and_bad_input_rejected():
    with pytest.raises(ValueError):
        estimate_tokens("swarm", 1000)
    with pytest.raises(ValueError):
        estimate_tokens("chat", -1)


def test_cost_uses_blended_price_per_million_tokens():
    # 150,000 tokens at $5 per million tokens is $0.75.
    assert estimate_cost_usd("multi_agent", 10_000, price_per_mtok=5.0) == pytest.approx(0.75)


def _decide(**kw):
    base = dict(task_value_usd=50.0, chat_tokens=10_000, price_per_mtok=5.0,
                parallelizable=True, shared_context=False, dependencies=0)
    base.update(kw)
    return multi_agent_decision(**base)


def test_parallel_high_value_task_justifies_multi_agent():
    d = _decide()
    assert d["decision"] == "multi_agent"
    assert d["incremental_cost_usd"] == pytest.approx(0.55)  # 0.75 - 0.20


def test_shared_context_forces_single_agent():
    d = _decide(shared_context=True)
    assert d["decision"] == "single_agent"
    assert any("shared context" in r for r in d["reasons"])


def test_many_dependencies_force_single_agent():
    assert _decide(dependencies=3)["decision"] == "single_agent"


def test_not_parallelizable_forces_single_agent():
    assert _decide(parallelizable=False)["decision"] == "single_agent"


def test_low_value_task_does_not_cover_the_extra_cost():
    # Course rule: the task value must be at least 10x the incremental cost.
    d = _decide(task_value_usd=1.0)
    assert d["decision"] == "single_agent"
    assert any("value" in r for r in d["reasons"])


def test_every_decision_carries_at_least_one_reason():
    assert _decide()["reasons"]
    assert _decide(shared_context=True)["reasons"]
