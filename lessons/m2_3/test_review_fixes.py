"""Regression tests for the code-review findings on M2.3 (R-M2M3A-10 to 13)."""
import json

import pytest

from fakes_m23 import FnClient, ScriptClient

p = pytest.importorskip("patterns", reason="patterns.py not found in LAB_DIR")






def test_a_failing_worker_reports_without_raising_keyerror():
    def boom(t):
        raise RuntimeError("down")
    plan = json.dumps([{"worker": "w", "task": "t"}])
    out = p.orchestrate(ScriptClient([plan, plan]), "goal", {"w": boom}, model="m", max_replans=1)
    assert out["status"] == "partial" and "down" in out["error"]




def test_two_yes_votes_of_three_still_carry_the_majority():
    texts = iter(['{"verdict": "yes"}', '{"verdict": "yes"}', "garbage"])
    out = p.vote(FnClient(lambda kw: next(texts)), "doc", "q?", model="m", n=3)
    assert out["decision"] is True










