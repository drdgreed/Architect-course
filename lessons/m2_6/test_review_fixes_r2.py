"""Round 2 regression tests for M2.6 (R2-lessons-m2-m3a-01, 02, 04, 12 and R2-config-03)."""
import json
import os
import subprocess
import sys

import pytest

from agent_lint import lint_agent
from plugin_lint import lint_managed_settings, lint_plugin
from workflow_lint import lint_workflow

HOOK = os.environ.get("HOOK_SCRIPT", "coc-plugin/hooks/block_destructive.py")
WORKFLOW = os.environ.get("WORKFLOW", ".github/workflows/coc-review.yml")


def hook(command):
    data = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    return subprocess.run([sys.executable, HOOK], input=data, capture_output=True, text=True, timeout=10).returncode


# --- 01: a backslash-newline continuation is deleted by bash before it parses --------------------
@pytest.mark.parametrize("cmd", [
    "rm \\\n-rf /tmp/x", "git push\\\n --force", "git\\\n push --force", "r\\\nm -rf x", "git reset --hard\\\n HEAD",
    'bash -c "rm \\\n-rf x"', "ls ; rm \\\n -rf x",
])
def test_a_line_continuation_does_not_hide_a_destructive_command(cmd):
    assert hook(cmd) == 2, cmd


@pytest.mark.parametrize("cmd", [
    "echo hi \\\n rm -rf x",  # the continuation joins these into one echo with arguments: harmless
    "ls \\\n -la", "echo 'a\\\nb'",
])
def test_a_line_continuation_does_not_over_block_ordinary_commands(cmd):
    assert hook(cmd) == 0, cmd


# --- 02: git and GNU rm accept abbreviated long options -------------------------------------------
@pytest.mark.parametrize("cmd", [
    "git reset --ha HEAD~1", "git clean --for -d", "git push --force-w origin main",
    "git push origin HEAD --force-if-includes", "git push --forc", "rm -r --forc x", "rm --rec --for x",
    "git clean --f -d",
])
def test_an_abbreviated_long_option_is_treated_as_the_option_it_abbreviates(cmd):
    assert hook(cmd) == 2, cmd


@pytest.mark.parametrize("cmd", ["git reset --soft HEAD~1", "git push --follow-tags", "git clean -n", "rm -r build",
                                 "git push --dry-run origin main", "git reset --mixed"])
def test_other_long_options_still_pass(cmd):
    assert hook(cmd) == 0, cmd


# --- 04 and R2-config-03: the workflow linter -------------------------------------------------------
def _wf():
    with open(WORKFLOW) as fh:
        return fh.read()


@pytest.mark.parametrize("flag", [
    '--allowedTools "Read" "Bash"', "--allowedTools Read Bash", '--allowedTools "Read" "Write"',
    '--allowedTools "Read Bash"', '--allowed-tools "Read" "Edit"', '--allowedTools="Read,Bash"',
])
def test_a_variadic_allowed_tools_list_is_checked_in_every_form(flag):
    text = _wf().replace('--allowedTools "Read,Grep"', flag)
    assert text != _wf()
    assert lint_workflow(text), flag


def test_a_scoped_variadic_list_and_the_reference_stay_clean():
    assert lint_workflow(_wf()) == []
    ok = _wf().replace('--allowedTools "Read,Grep"', '--allowedTools "Read" "Grep" "Bash(git diff *)"')
    assert lint_workflow(ok) == []


PWN_BASE = """name: r
on:
%s
concurrency:
  group: r
permissions:
  contents: read
  pull-requests: write
jobs:
  r:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v4
        with:
          ref: %s
          persist-credentials: false
%s      - uses: anthropics/claude-code-action@v1
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
          claude_args: '--max-turns 5 --allowedTools "Read,Grep"'
"""


@pytest.mark.parametrize("trigger,ref", [
    ("  issue_comment:\n    types: [created]", "refs/pull/${{ github.event.issue.number }}/head"),
    ("  workflow_run:\n    workflows: [CI]\n    types: [completed]", "${{ github.event.workflow_run.head_sha }}"),
    ("  pull_request_review_comment:\n    types: [created]", "${{ github.event.pull_request.head.sha }}"),
])
def test_other_secret_holding_triggers_that_read_the_pull_request_head_are_flagged(trigger, ref):
    problems = " | ".join(lint_workflow(PWN_BASE % (trigger, ref, "")))
    assert "pwn request" in problems, problems


def test_a_run_step_in_the_job_that_holds_the_credential_is_flagged():
    text = PWN_BASE % ("  pull_request:\n    types: [opened]", "${{ github.sha }}", "      - run: npm test\n")
    assert any("run:" in p for p in lint_workflow(text))
    assert lint_workflow(PWN_BASE % ("  pull_request:\n    types: [opened]", "${{ github.sha }}", "")) == []


def test_checkout_without_persist_credentials_false_is_flagged():
    text = _wf().replace("          persist-credentials: false\n", "")
    assert any("persist-credentials" in p for p in lint_workflow(text))


# --- 12: scoped Bash, permission overrides, wrong shapes ----------------------------------------------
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


@pytest.mark.parametrize("tools,extra", [
    ("Bash(git status), Read", ""), ("[Read, Bash(*)]", ""), ("Read", "permissionMode: bypassPermissions\n"),
    ("Read", "permissionMode: acceptEdits\n"), ("Read", "mcpServers: x\n"), ("Read", "hooks: x\n"),
])
def test_agent_lint_flags_scoped_shell_and_permission_overrides(tools, extra):
    assert lint_agent(AGENT % (tools, extra)), (tools, extra)


def test_agent_lint_accepts_a_read_only_worker():
    assert lint_agent(AGENT % ("Read, Grep", "permissionMode: plan\n")) == []


@pytest.mark.parametrize("text", ["[]", '{"permissions": []}', '{"permissions": {"deny": "rm"}}', "5", "null",
                                  "[" * 100000])
def test_managed_settings_lint_never_crashes_on_a_wrong_shape(text):
    assert isinstance(lint_managed_settings(text), list)


@pytest.mark.parametrize("hooks", ["[]", '{"hooks": []}', '{"hooks": {"PreToolUse": [5]}}',
                                   '{"hooks": {"PreToolUse": [{"hooks": [1]}]}}', '{"hooks": {"PreToolUse": 3}}'])
def test_plugin_lint_never_crashes_on_a_wrong_shaped_hooks_file(tmp_path, hooks):
    import shutil
    here = os.environ.get("PLUGIN_DIR", "coc-plugin")
    dst = tmp_path / "p"
    shutil.copytree(here, str(dst))
    (dst / "hooks" / "hooks.json").write_text(hooks)
    assert lint_plugin(str(dst))
