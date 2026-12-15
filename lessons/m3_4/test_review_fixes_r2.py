"""Round 2 regression tests for M3.4 (R2-lessons-m2-m3a-01, 03, 09, 15)."""
import json
import os
import subprocess
import sys

import pytest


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






def test_the_guard_hook_is_registered_with_on_failure_block():
    with open(SETTINGS) as fh:
        cfg = json.load(fh)
    handlers = [h for e in cfg["hooks"]["PreToolUse"] for h in e["hooks"]]
    assert handlers and all(h.get("onFailure") == "block" for h in handlers)




