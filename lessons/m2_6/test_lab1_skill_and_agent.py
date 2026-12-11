# lessons/m2_6/test_lab1_skill_and_agent.py: learners run these, they do not write them.
# Place next to skill_lint.py and agent_lint.py. Your files:
#   SKILL_PATH=coc-plugin/skills/refund-triage/SKILL.md  AGENT_PATH=coc-plugin/agents/refund-reviewer.md
#   FORK_SKILL_PATH=coc-plugin/skills/refund-audit/SKILL.md
import os

import pytest

from agent_lint import lint_agent
from skill_lint import lint_skill

SKILL_PATH = os.environ.get("SKILL_PATH", "coc-plugin/skills/refund-triage/SKILL.md")
AGENT_PATH = os.environ.get("AGENT_PATH", "coc-plugin/agents/refund-reviewer.md")
FORK_SKILL_PATH = os.environ.get("FORK_SKILL_PATH", "coc-plugin/skills/refund-audit/SKILL.md")

GOOD_SKILL = """---
name: refund-triage
description: Classifies a refund request as auto, review or refuse against policy. Use when a refund request arrives.
allowed-tools: Read Grep Bash(git diff *)
disable-model-invocation: true
---
Read the request and the policy file named in it. Return one of auto, review or refuse with one
sentence of reasoning and the policy line you relied on.
"""


def test_checker_accepts_a_good_skill():
    assert lint_skill(GOOD_SKILL) == []


def test_checker_flags_bare_bash():
    assert any("bare Bash" in p for p in lint_skill(GOOD_SKILL.replace("Bash(git diff *)", "Bash")))


def test_checker_flags_side_effects_without_manual_invocation():
    text = GOOD_SKILL.replace("disable-model-invocation: true\n", "")
    assert any("disable-model-invocation" in p for p in lint_skill(text))


def test_checker_flags_agent_without_fork():
    assert any("context: fork" in p for p in lint_skill(GOOD_SKILL.replace("---\nRead", "agent: Explore\n---\nRead", 1)))


def test_checker_flags_destructive_dynamic_context():
    text = GOOD_SKILL + "\n!`rm -rf build`\n"
    assert any("read-only" in p for p in lint_skill(text))


@pytest.fixture(scope="module")
def skill():
    if not os.path.exists(SKILL_PATH):
        pytest.fail("no skill at %s" % SKILL_PATH)
    return open(SKILL_PATH, encoding="utf-8").read()


@pytest.fixture(scope="module")
def agent():
    if not os.path.exists(AGENT_PATH):
        pytest.fail("no subagent at %s" % AGENT_PATH)
    return open(AGENT_PATH, encoding="utf-8").read()


def test_my_skill_passes(skill):
    assert lint_skill(skill) == []


def test_my_subagent_passes(agent):
    assert lint_agent(agent) == []


def test_my_skill_and_subagent_have_different_names(skill, agent):
    from agent_lint import parse_agent_file
    from skill_lint import parse_skill
    assert parse_skill(skill)[0]["name"] != parse_agent_file(agent)[0]["name"]


@pytest.fixture(scope="module")
def fork_skill():
    if not os.path.exists(FORK_SKILL_PATH):
        pytest.fail("no forked skill at %s" % FORK_SKILL_PATH)
    return open(FORK_SKILL_PATH, encoding="utf-8").read()


def test_my_forked_skill_passes_the_skill_checker(fork_skill):
    assert lint_skill(fork_skill) == []


def test_my_forked_skill_runs_in_a_subagent(fork_skill):
    from skill_lint import parse_skill
    fm, body = parse_skill(fork_skill)
    assert fm.get("context") == "fork"
    assert fm.get("agent"), "name the subagent type that runs it, for example Explore"
    assert body.strip(), "a forked skill needs a task in its body, not only guidelines"


def test_my_forked_skill_is_read_only_and_not_the_triage_skill(skill, fork_skill):
    from skill_lint import parse_skill
    fm, _ = parse_skill(fork_skill)
    assert not any(t in fm["allowed-tools"] for t in ("Write", "Edit", "Bash"))
    assert fm["name"] != parse_skill(skill)[0]["name"]
