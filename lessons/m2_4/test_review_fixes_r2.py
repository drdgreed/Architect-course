"""Round 2 regression tests for M2.4 (R2-lessons-m2-m3a-07, 12)."""
import pytest

from agent_lint import lint_agent
from agent_tree_guards import validate_worker_result

SCHEMA = {"answer": str}


def nest(value, depth):
    for _ in range(depth):
        value = [value]
    return value






def test_an_ordinary_shallow_result_is_still_clean():
    assert validate_worker_result({"answer": "fine", "extra": nest("hello", 3)}, SCHEMA) == []


AGENT = """---
name: reviewer
description: Reviews refund-policy answers for mistakes and reports findings only.
tools: %s
model: haiku
maxTurns: 5
%s---
You review refund-policy answers. Read the files you are given, compare each claim to the policy text, and return
a JSON list of findings with the file and the line. Never change a file.
"""


@pytest.mark.parametrize("tools,extra", [("Bash(git status), Read", ""), ("Read", "permissionMode: bypassPermissions\n"),
                                         ("Read", "mcpServers: x\n")])
def test_agent_lint_flags_scoped_shell_and_permission_overrides(tools, extra):
    assert lint_agent(AGENT % (tools, extra))


def test_agent_lint_accepts_a_read_only_worker():
    assert lint_agent(AGENT % ("Read, Grep", "")) == []
