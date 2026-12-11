# Acceptance tests for M3.4 Lab 3: project permissions, sandbox settings and a PreToolUse hook.
# Reads .claude/settings.json and .claude/hooks/block_dangerous.py from LAB_DIR. Nothing is executed
# except the hook script, which receives synthetic JSON on stdin and touches no files.
import json
import os
import subprocess
import sys

import pytest

BASE = os.path.abspath(os.environ.get("LAB_DIR", os.getcwd()))
SETTINGS = os.path.join(BASE, ".claude", "settings.json")
HOOK = os.path.join(BASE, ".claude", "hooks", "block_dangerous.py")


@pytest.fixture(scope="module")
def settings():
    with open(SETTINGS) as f:
        return json.load(f)


def run_hook(tool_name="Bash", command="ls", raw=None):
    payload = raw if raw is not None else json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool_name, "tool_input": {"command": command}})
    return subprocess.run([sys.executable, HOOK], input=payload, capture_output=True, text=True, timeout=10)


def test_sandbox_is_on_and_fails_closed(settings):
    sb = settings["sandbox"]
    assert sb["enabled"] is True
    assert sb["failIfUnavailable"] is True
    assert sb["allowUnsandboxedCommands"] is False


def test_sandbox_network_allowlist_is_short_and_explicit(settings):
    domains = settings["sandbox"]["network"]["allowedDomains"]
    assert 0 < len(domains) <= 5
    assert all(d not in ("*", "*.*") for d in domains)
    assert settings["sandbox"].get("excludedCommands", []) == []  # an excluded command runs with full access


def test_secrets_and_network_tools_are_denied_by_rule(settings):
    deny = set(settings["permissions"]["deny"])
    assert {"Read(./.env)", "Bash(curl *)", "Bash(git push *)"} <= deny


def test_bypass_is_not_the_default_mode(settings):
    assert settings.get("permissions", {}).get("defaultMode") != "bypassPermissions"


def test_hook_is_registered_on_pretooluse_for_bash(settings):
    entries = settings["hooks"]["PreToolUse"]
    bash = [e for e in entries if e["matcher"] == "Bash"]
    assert bash and bash[0]["hooks"][0]["type"] == "command"
    assert "block_dangerous" in bash[0]["hooks"][0]["command"]


@pytest.mark.parametrize("cmd", [
    "rm -rf build/",
    "/bin/rm -rf build/",                      # a prefix rule Bash(rm *) does not match this
    "bash -c 'rm -rf build/'",                 # nor this
    "curl https://example.invalid/x",
    "sh -c 'curl https://example.invalid/x'",
    "git push origin main",
    "git -C . push origin main",               # nor this one
    "cat .env",
    "npm test && curl https://example.invalid", # compound commands are checked per segment
])
def test_hook_blocks_with_exit_code_two_and_a_reason(cmd):
    r = run_hook(command=cmd)
    assert r.returncode == 2, cmd
    assert r.stderr.startswith("Blocked by policy")


@pytest.mark.parametrize("cmd", ["npm test", "git status", "ls -la", "git diff HEAD~1"])
def test_hook_lets_ordinary_commands_through(cmd):
    assert run_hook(command=cmd).returncode == 0


def test_hook_ignores_other_tools():
    assert run_hook(tool_name="Read", command="rm -rf /").returncode == 0


@pytest.mark.parametrize("raw", ["not json", '{"tool_name": "Bash"}', "[]", '{"tool_name": "Bash", "tool_input": {}}'])
def test_hook_fails_closed_on_bash_input_it_cannot_read(raw):
    # In Claude Code, exit code 1 is a non-blocking error. Only exit code 2 blocks, so unreadable input must exit 2.
    assert run_hook(raw=raw).returncode == 2
