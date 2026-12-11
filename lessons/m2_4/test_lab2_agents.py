# lessons/m2_4/test_lab2_agents.py: learners run these, they do not write them.
# Copy this file and agent_lint.py next to your project's .claude/ directory, then:
#   AGENTS_DIR=.claude/agents pytest -q --tb=short test_lab2_agents.py
import os

import pytest

from agent_lint import lint_agent, lint_directory, parse_agent_file

AGENTS_DIR = os.environ.get("AGENTS_DIR", ".claude/agents")

GOOD = """---
name: source-reader
description: Reads one source and returns a short sourced answer. Use for each sub-question.
tools: Read, Grep, Glob
model: haiku
maxTurns: 8
---
You answer one research sub-question from the files you are given. Return two or three
sentences and the file path you used. If the sources do not answer it, say so.
"""


# --- the checker itself -------------------------------------------------------------

def test_checker_accepts_a_good_definition():
    assert lint_agent(GOOD) == []


def test_checker_flags_inherited_tools():
    assert any("inherits every tool" in p for p in lint_agent(GOOD.replace("tools: Read, Grep, Glob\n", "")))


def test_checker_flags_write_and_shell_tools_on_a_worker():
    assert any("write or shell" in p for p in lint_agent(GOOD.replace("Glob", "Glob, Bash")))


def test_checker_flags_missing_turn_cap_and_unknown_field():
    text = GOOD.replace("maxTurns: 8\n", "maxturns: 8\n")
    problems = lint_agent(text)
    assert any("maxTurns is required" in p for p in problems)
    assert any("unknown field" in p for p in problems)


def test_checker_rejects_text_without_frontmatter():
    assert lint_agent("just a prompt") == ["file must start with a --- frontmatter line"]


# --- the learner's artifact ---------------------------------------------------------

@pytest.fixture(scope="module")
def results():
    if not os.path.isdir(AGENTS_DIR):
        pytest.fail("no agents directory at %s" % AGENTS_DIR)
    return lint_directory(AGENTS_DIR)


def test_three_agents_are_defined(results):
    assert len(results) == 3, "HW-2.4 asks for a planner and two workers"


def test_every_definition_passes_the_checker(results):
    failing = {f: p for f, p in results.items() if p}
    assert not failing, failing


def test_one_planner_and_two_workers_have_distinct_jobs(results):
    names = []
    for fname in results:
        with open(os.path.join(AGENTS_DIR, fname), encoding="utf-8") as fh:
            fm, _ = parse_agent_file(fh.read())
        names.append(fm["name"])
    assert len(set(names)) == 3
    assert any("plan" in n for n in names), "name one agent as the planner"


def test_checker_reads_a_bracketed_tools_list_and_still_flags_write_tools():
    assert lint_agent(GOOD.replace("tools: Read, Grep, Glob", "tools: [Read, Grep]")) == []
    assert any("write or shell" in p for p in lint_agent(GOOD.replace("tools: Read, Grep, Glob", "tools: [Read, Write]")))


def test_checker_stops_on_a_block_list_of_tools():
    text = GOOD.replace("tools: Read, Grep, Glob", "tools:\n  - Read")
    assert any("cannot parse frontmatter line" in p for p in lint_agent(text))
