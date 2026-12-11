# lessons/m2_4/test_lab3_sdk_run_config.py: learners run these, they do not write them.
import pytest

from sdk_run_config import build_run_config

AGENTS = {
    "research-planner": {"description": "Plans three sub-questions. Use first.", "prompt": "You plan research.",
                         "tools": ["Read", "Grep", "Glob"], "model": "sonnet", "maxTurns": 6},
    "source-reader": {"description": "Answers one sub-question. Use once per question.", "prompt": "You answer.",
                      "tools": ["Read", "Grep", "Glob"], "model": "haiku", "maxTurns": 8},
}


def test_agent_tool_is_pre_approved_and_nothing_writes():
    cfg = build_run_config(AGENTS, budget_usd=2.0)
    assert "Agent" in cfg["allowed_tools"]
    assert not {"Write", "Edit", "Bash"} & set(cfg["allowed_tools"])


def test_budget_cap_is_required_and_bounded():
    assert build_run_config(AGENTS, budget_usd=2.0)["max_budget_usd"] == 2.0
    for bad in (0, -1, 5.01, None):
        with pytest.raises(ValueError):
            build_run_config(AGENTS, budget_usd=bad)


def test_depth_and_concurrency_limits_are_string_env_values():
    env = build_run_config(AGENTS, budget_usd=2.0, depth=1, concurrency=3)["env"]
    assert env["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"] == "1"
    assert env["CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS"] == "3"


def test_every_agent_keeps_a_turn_cap_and_tool_allowlist():
    cfg = build_run_config(AGENTS, budget_usd=2.0)
    for name, agent in cfg["agents"].items():
        assert agent["maxTurns"] <= 25, name
        assert agent["tools"], name


def test_agent_without_turn_cap_is_rejected():
    broken = {"x": {"description": "d" * 50, "prompt": "p", "tools": ["Read"], "model": "haiku"}}
    with pytest.raises(ValueError):
        build_run_config(broken, budget_usd=1.0)


def test_permission_mode_never_bypass():
    cfg = build_run_config(AGENTS, budget_usd=2.0)
    assert cfg["permission_mode"] in {"default", "plan", "dontAsk"}
    with pytest.raises(ValueError):
        build_run_config(AGENTS, budget_usd=2.0, permission_mode="bypassPermissions")
