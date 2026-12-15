"""Round 2 regression tests for M2.3 (R2-lessons-m2-m3a-13, 14)."""
import pytest

from fakes_m23 import ScriptClient

p = pytest.importorskip("patterns", reason="patterns.py not found in LAB_DIR")






def _replan_setup(reuse):
    calls = []

    def w1(task):
        calls.append("w1")
        return "charged"

    state = {"w2": 0}

    def w2(task):
        calls.append("w2")
        state["w2"] += 1
        if state["w2"] == 1:
            raise RuntimeError("w2 failed once")
        return "ok"
    plan = '[{"worker": "w1", "task": "charge"}, {"worker": "w2", "task": "x"}]'
    out = p.orchestrate(ScriptClient([plan, plan, "final"]), "goal", {"w1": w1, "w2": w2}, model="m",
                        reuse_results=reuse)
    return out, calls


def test_a_replan_reruns_a_finished_worker_by_default():
    out, calls = _replan_setup(False)
    assert out["status"] == "ok" and calls == ["w1", "w2", "w1", "w2"]


def test_reuse_results_skips_a_worker_that_already_succeeded():
    out, calls = _replan_setup(True)
    assert out["status"] == "ok" and calls == ["w1", "w2", "w2"]
