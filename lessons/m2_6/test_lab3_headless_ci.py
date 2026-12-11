# lessons/m2_6/test_lab3_headless_ci.py: learners run these, they do not write them.
# Needs workflow_lint.py (provided) and your headless_cmd.py. Workflow file: WORKFLOW=.github/workflows/coc-review.yml
import json
import os

import pytest

from headless_cmd import MissingStructuredOutput, build_command, parse_result
from workflow_lint import lint_workflow

WORKFLOW = os.environ.get("WORKFLOW", ".github/workflows/coc-review.yml")
SCHEMA = '{"type":"object","properties":{"verdict":{"type":"string"}},"required":["verdict"]}'


# --- the command builder (you direct Claude Code to write headless_cmd.py) ------------

def test_default_command_is_bare_json_capped_and_scoped():
    cmd = build_command("Summarize README.md", allowed_tools=["Read"], budget_usd=1.0)
    assert cmd[:2] == ["claude", "-p"]
    assert "--bare" in cmd
    assert cmd[cmd.index("--output-format") + 1] == "json"
    assert cmd[cmd.index("--max-budget-usd") + 1] == "1.0"
    assert cmd[cmd.index("--allowedTools") + 1] == "Read"
    assert "--max-turns" in cmd


def test_schema_is_passed_through():
    cmd = build_command("x", allowed_tools=["Read"], budget_usd=1.0, json_schema=SCHEMA)
    assert cmd[cmd.index("--json-schema") + 1] == SCHEMA


def test_hooks_or_plugins_needed_means_no_bare():
    # --bare skips auto-discovery of hooks, skills, subagents, MCP servers and CLAUDE.md. The docs do not say
    # whether a plugin's hook survives it (UNVERIFIED), so a run that depends on a hook leaves --bare off.
    cmd = build_command("x", allowed_tools=["Read"], budget_usd=1.0, needs_hooks=True)
    assert "--bare" not in cmd


@pytest.mark.parametrize("bad", [0, -1, 5.01, None])
def test_budget_is_required_and_capped(bad):
    with pytest.raises(ValueError):
        build_command("x", allowed_tools=["Read"], budget_usd=bad)


def test_unsafe_options_are_refused():
    with pytest.raises(ValueError):
        build_command("x", allowed_tools=["Bash"], budget_usd=1.0)  # bare Bash pre-approves every command
    with pytest.raises(ValueError):
        build_command("x", allowed_tools=[], budget_usd=1.0)
    cmd = build_command("x", allowed_tools=["Read"], budget_usd=1.0)
    assert "--dangerously-skip-permissions" not in cmd
    assert cmd[cmd.index("--permission-mode") + 1] == "dontAsk"


def test_scoped_bash_is_allowed():
    cmd = build_command("x", allowed_tools=["Bash(git diff *)", "Read"], budget_usd=1.0)
    assert cmd[cmd.index("--allowedTools") + 1] == "Bash(git diff *),Read"


def test_parse_result_returns_structured_output_and_cost():
    out = json.dumps({"result": "ok", "structured_output": {"verdict": "pass"}, "total_cost_usd": 0.12,
                      "session_id": "abc"})
    parsed = parse_result(out, expect_schema=True)
    assert parsed["structured_output"] == {"verdict": "pass"}
    assert parsed["total_cost_usd"] == 0.12


def test_missing_structured_output_is_an_error_when_a_schema_was_requested():
    out = json.dumps({"result": "I cannot help with that.", "total_cost_usd": 0.01})
    with pytest.raises(MissingStructuredOutput):
        parse_result(out, expect_schema=True)
    assert parse_result(out, expect_schema=False)["result"].startswith("I cannot")


# --- the workflow (provided checker, your file) ---------------------------------------

GOOD = """name: COC review
on:
  pull_request:
    types: [opened, synchronize]
concurrency:
  group: coc-review-${{ github.ref }}
  cancel-in-progress: true
jobs:
  review:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: read
      pull-requests: write
      id-token: write
    steps:
      - uses: actions/checkout@v6
        with:
          fetch-depth: 1
          persist-credentials: false
      - uses: anthropics/claude-code-action@v1
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
          prompt: "Review this pull request for refund-policy mistakes."
          claude_args: '--max-turns 8 --allowedTools "Read,Grep"'
"""


def test_checker_accepts_a_bounded_workflow():
    assert lint_workflow(GOOD) == []


@pytest.mark.parametrize("old,new,needle", [
    ("    timeout-minutes: 10\n", "", "timeout-minutes"),
    ("concurrency:\n  group: coc-review-${{ github.ref }}\n  cancel-in-progress: true\n", "", "concurrency"),
    ("--max-turns 8 ", "", "--max-turns"),
    ("${{ secrets.ANTHROPIC_API_KEY }}", "sk-ant-literal0000000", "secret"),
    ('--allowedTools "Read,Grep"', '--allowedTools "Bash"', "Bash"),
    ("claude-code-action@v1", "claude-code-action@main", "@v1"),
    ("      contents: read\n", "      contents: write\n", "contents"),
])
def test_checker_flags_each_missing_control(old, new, needle):
    problems = lint_workflow(GOOD.replace(old, new))
    assert any(needle in p for p in problems), problems


@pytest.fixture(scope="module")
def mine():
    if not os.path.exists(WORKFLOW):
        pytest.fail("no workflow at %s" % WORKFLOW)
    return open(WORKFLOW, encoding="utf-8").read()


def test_my_workflow_passes_the_checker(mine):
    assert lint_workflow(mine) == []
