# lessons/m2_6/test_lab2b_stop_and_post_hooks.py: learners run these, they do not write them.
# POST_HOOK_SCRIPT=coc-plugin/hooks/log_edit.py  STOP_HOOK_SCRIPT=coc-plugin/hooks/stop_gate.py
# HOOKS_JSON=coc-plugin/hooks/hooks.json  pytest -q --tb=short test_lab2b_stop_and_post_hooks.py
import json
import os
import subprocess
import sys

import pytest

POST = os.environ.get("POST_HOOK_SCRIPT", "coc-plugin/hooks/log_edit.py")
STOP = os.environ.get("STOP_HOOK_SCRIPT", "coc-plugin/hooks/stop_gate.py")
HOOKS_JSON = os.environ.get("HOOKS_JSON", "coc-plugin/hooks/hooks.json")


@pytest.fixture(autouse=True)
def scripts_exist():
    for path in (POST, STOP):
        if not os.path.exists(path):
            pytest.fail("no hook script at %s" % path)


def run(script, state, payload=None, raw=None):
    data = raw if raw is not None else json.dumps(payload if payload is not None else {})
    env = dict(os.environ, COC_STATE_DIR=str(state))
    p = subprocess.run([sys.executable, script], input=data, capture_output=True, text=True, timeout=10, env=env)
    return p.returncode, p.stderr


def edit(path="app.py"):
    return {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": path}}


def bash(cmd):
    return {"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": cmd}}


STOP_EVENT = {"hook_event_name": "Stop"}


def test_post_hook_logs_the_edited_file(tmp_path):
    code, _ = run(POST, tmp_path, edit("src/app.py"))
    assert code == 0
    assert "src/app.py" in (tmp_path / "edits.log").read_text()


def test_post_hook_records_a_test_run_only_for_pytest(tmp_path):
    run(POST, tmp_path, bash("ls -la"))
    assert not (tmp_path / "tests-ran").exists()
    run(POST, tmp_path, bash("pytest -q --tb=short"))
    assert (tmp_path / "tests-ran").exists()


def test_an_edit_after_the_tests_makes_the_run_stale(tmp_path):
    run(POST, tmp_path, bash("pytest -q"))
    run(POST, tmp_path, edit())
    assert not (tmp_path / "tests-ran").exists()


@pytest.mark.parametrize("raw", ["not json", "{}", "[]", ""])
def test_post_hook_never_blocks_on_bad_input(tmp_path, raw):
    assert run(POST, tmp_path, raw=raw)[0] == 0


def test_stop_allows_when_nothing_was_edited(tmp_path):
    assert run(STOP, tmp_path, STOP_EVENT)[0] == 0


def test_stop_blocks_after_edits_without_tests_and_says_why(tmp_path):
    run(POST, tmp_path, edit())
    code, err = run(STOP, tmp_path, STOP_EVENT)
    assert code == 2
    assert err.strip(), "a block must say why on stderr"


def test_stop_allows_once_tests_ran_after_the_last_edit(tmp_path):
    run(POST, tmp_path, edit())
    run(POST, tmp_path, bash("python3 -m pytest -q"))
    assert run(STOP, tmp_path, STOP_EVENT)[0] == 0


def test_stop_blocks_at_most_twice_so_a_session_is_never_trapped(tmp_path):
    run(POST, tmp_path, edit())
    codes = [run(STOP, tmp_path, STOP_EVENT)[0] for _ in range(4)]
    assert codes[0] == 2
    assert codes[-1] == 0
    assert codes.count(2) <= 2


def test_stop_does_not_crash_on_unreadable_input(tmp_path):
    assert run(STOP, tmp_path, raw="not json")[0] in (0, 2)


def test_hooks_json_registers_post_tool_use_and_stop():
    cfg = json.load(open(HOOKS_JSON))["hooks"]
    for event, script in (("PostToolUse", "log_edit"), ("Stop", "stop_gate")):
        handlers = [h for e in cfg[event] for h in e["hooks"]]
        assert handlers, event
        assert all(h["type"] == "command" for h in handlers)
        assert any(script in h["command"] and "${CLAUDE_PLUGIN_ROOT}" in h["command"] for h in handlers), event


def test_the_pre_tool_use_hook_is_still_registered():
    cfg = json.load(open(HOOKS_JSON))["hooks"]
    assert any(e.get("matcher") == "Bash" for e in cfg["PreToolUse"])
