"""Round 2 regression tests for M3.4 (R2-lessons-m2-m3a-01, 03, 09, 15)."""
import json
import os
import subprocess
import sys
import time

import pytest

from skill_audit import audit_skill

BASE = os.path.abspath(os.environ.get("LAB_DIR", os.getcwd()))
HOOK = os.path.join(BASE, ".claude", "hooks", "block_dangerous.py")
SETTINGS = os.path.join(BASE, ".claude", "settings.json")


def hook(command):
    data = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    return subprocess.run([sys.executable, HOOK], input=data, capture_output=True, text=True, timeout=10).returncode


@pytest.mark.parametrize("cmd", ["rm \\\n-rf x", "rm\\\n x", "git push\\\n origin main", "git\\\n push", "r\\\nm x",
                                 "curl\\\n http://x"])
def test_a_line_continuation_does_not_hide_a_denied_command(cmd):
    assert hook(cmd) == 2, cmd


@pytest.mark.parametrize("cmd", ["cat secret?/key", "cat s*ts/key", "cat ./sec[r]ets/x", "cat SECRET?/k", "cat .e*",
                                 "cat sec*"])
def test_glob_spellings_of_a_sensitive_name_are_blocked(cmd):
    assert hook(cmd) == 2, cmd


@pytest.mark.parametrize("cmd", ["ls *", "cat src/*.py", "ls ?", "cat docs/[ab]*.md", "git status"])
def test_a_bare_wildcard_and_ordinary_globs_still_pass(cmd):
    assert hook(cmd) == 0, cmd


def test_the_guard_hook_is_registered_with_on_failure_block():
    with open(SETTINGS) as fh:
        cfg = json.load(fh)
    handlers = [h for e in cfg["hooks"]["PreToolUse"] for h in e["hooks"]]
    assert handlers and all(h.get("onFailure") == "block" for h in handlers)


def test_a_named_pipe_in_a_skill_folder_is_a_finding_and_does_not_hang(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo on this platform")
    skill = tmp_path / "skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text("# plain skill\n")
    os.mkfifo(str(skill / "pipe"))
    code = ("import sys, json; sys.path.insert(0, %r); from skill_audit import audit_skill; "
            "print(json.dumps(audit_skill(%r)))" % (BASE, str(skill)))
    start = time.time()
    out = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=5)
    assert time.time() - start < 5
    result = json.loads(out.stdout)
    assert any(f["category"] == "special_file" and f["tier"] == "high" for f in result["findings"])
    assert result["verdict"] == "reject_pending_review"


def test_an_oversize_file_is_reported_not_read(tmp_path):
    skill = tmp_path / "skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text("# plain\n")
    (skill / "big.md").write_bytes(b"a" * (1024 * 1024 + 1))
    assert any(f["category"] == "oversize" for f in audit_skill(str(skill))["findings"])
