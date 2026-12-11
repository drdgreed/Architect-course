"""Lab 5 acceptance tests: orchestrator-workers with validation and one re-plan (offline)."""
import json

import pytest

from fakes_m23 import ScriptClient, prompt_of

p = pytest.importorskip("patterns", reason="patterns.py not found in LAB_DIR")


def plan(*pairs):
    return json.dumps([{"worker": w, "task": t} for w, t in pairs])


def workers(log=None, fail=()):
    def mk(name):
        def run(task):
            if name in fail:
                raise RuntimeError(f"{name} is down")
            (log if log is not None else []).append((name, task))
            return f"{name}:{task}"
        return run
    return {n: mk(n) for n in ("researcher", "writer", "checker")}


def test_plan_run_synthesize():
    log = []
    c = ScriptClient([plan(("researcher", "find policy"), ("writer", "draft reply")), "FINAL ANSWER"])
    out = p.orchestrate(c, "Answer the refund question", workers(log), model="m")
    assert out["status"] == "ok" and out["final"] == "FINAL ANSWER" and out["replans"] == 0
    assert log == [("researcher", "find policy"), ("writer", "draft reply")]
    assert "researcher:find policy" in prompt_of(c.calls[1])        # synthesis sees worker results


def test_unknown_worker_in_plan_is_refused_before_any_worker_runs():
    log = []
    out = p.orchestrate(ScriptClient([plan(("hacker", "x"))]), "g", workers(log), model="m")
    assert out["status"] == "bad_plan" and not log


def test_oversized_plan_is_refused():
    big = plan(*[("writer", f"t{i}") for i in range(6)])
    out = p.orchestrate(ScriptClient([big]), "g", workers(), model="m", max_subtasks=5)
    assert out["status"] == "bad_plan"


def test_worker_failure_triggers_one_replan_with_the_failure_in_the_prompt():
    c = ScriptClient([plan(("researcher", "a")), plan(("writer", "b")), "DONE"])
    out = p.orchestrate(c, "g", workers(fail=("researcher",)), model="m", max_replans=1)
    assert out["status"] == "ok" and out["replans"] == 1 and out["final"] == "DONE"
    assert "researcher is down" in prompt_of(c.calls[1])


def test_replans_are_capped_and_partial_results_are_returned():
    c = ScriptClient([plan(("writer", "ok"), ("researcher", "boom")), plan(("researcher", "boom again"))])
    out = p.orchestrate(c, "g", workers(fail=("researcher",)), model="m", max_replans=1)
    assert out["status"] == "partial" and out["final"] is None and out["replans"] == 1
    assert "researcher is down" in out["error"] and len(c.calls) == 2


def test_non_json_plan_is_a_bad_plan_not_a_crash():
    out = p.orchestrate(ScriptClient(["First I will research."]), "g", workers(), model="m")
    assert out["status"] == "bad_plan"
