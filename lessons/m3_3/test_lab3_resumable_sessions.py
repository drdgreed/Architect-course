# Acceptance tests for M3.3 Lab 3: resumable runs built on session ids. The agent is a fake.
import json

import pytest

from resumable import ResumableRun


class FakeAgent:
    """Mimics the parts of an SDK or `claude -p` run that matter: it returns a session id and a result subtype."""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def __call__(self, prompt, resume=None, fork=False):
        self.calls.append({"prompt": prompt, "resume": resume, "fork": fork})
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def test_a_turn_cap_is_recovered_by_resuming_the_same_session(tmp_path):
    agent = FakeAgent([
        {"session_id": "sess-1", "result": "", "subtype": "error_max_turns"},
        {"session_id": "sess-1", "result": "done", "subtype": "success"},
    ])
    run = ResumableRun(str(tmp_path / "state.json"), agent)
    assert run.start("t1", "migrate the files")["status"] == "error_max_turns"
    assert run.resume("t1", "continue")["status"] == "success"
    assert agent.calls[1]["resume"] == "sess-1" and agent.calls[1]["fork"] is False


def test_state_survives_a_process_restart(tmp_path):
    path = str(tmp_path / "state.json")
    agent = FakeAgent([{"session_id": "sess-9", "result": "", "subtype": "error_max_budget_usd"}])
    ResumableRun(path, agent).start("t1", "go")
    assert json.load(open(path))["t1"]["session_id"] == "sess-9"
    agent2 = FakeAgent([{"session_id": "sess-9", "result": "ok", "subtype": "success"}])
    assert ResumableRun(path, agent2).resume("t1", "carry on")["status"] == "success"
    assert agent2.calls[0]["resume"] == "sess-9"


def test_a_finished_task_is_not_run_again(tmp_path):
    agent = FakeAgent([{"session_id": "s", "result": "ok", "subtype": "success"}])
    run = ResumableRun(str(tmp_path / "s.json"), agent)
    run.start("t1", "send the refund email")
    run.start("t1", "send the refund email")
    assert len(agent.calls) == 1


def test_a_crash_before_any_session_id_restarts_fresh_with_saved_notes(tmp_path):
    agent = FakeAgent([RuntimeError("process killed"), {"session_id": "s2", "result": "ok", "subtype": "success"}])
    run = ResumableRun(str(tmp_path / "s.json"), agent)
    assert run.start("t1", "go")["status"] == "interrupted"
    run.resume("t1", "go again")
    assert agent.calls[1]["resume"] is None
    assert "process killed" in agent.calls[1]["prompt"]


def test_fork_gets_a_new_session_and_leaves_the_original_alone(tmp_path):
    agent = FakeAgent([
        {"session_id": "orig", "result": "plan A", "subtype": "success"},
        {"session_id": "branch", "result": "plan B", "subtype": "success"},
    ])
    run = ResumableRun(str(tmp_path / "s.json"), agent)
    run.start("t1", "analyse")
    run.fork("t1", "t1-alt", "try the other approach")
    assert agent.calls[1] == {"prompt": "try the other approach", "resume": "orig", "fork": True}
    assert run.state["t1"]["session_id"] == "orig" and run.state["t1-alt"]["session_id"] == "branch"


def test_cannot_fork_a_task_without_a_session(tmp_path):
    agent = FakeAgent([RuntimeError("boom")])
    run = ResumableRun(str(tmp_path / "s.json"), agent)
    run.start("t1", "go")
    with pytest.raises(ValueError):
        run.fork("t1", "t2", "x")
