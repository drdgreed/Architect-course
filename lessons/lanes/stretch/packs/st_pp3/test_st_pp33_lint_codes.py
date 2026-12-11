# ST-PP3.3: the two finding codes the main deploy-plan tests never asserted (R-LA-28e).
import copy
import datetime
import json
import os

import plan_lint as pl

HERE = os.path.dirname(os.path.abspath(__file__))


def _lint(plan):
    return pl.lint(plan, today=datetime.date(2026, 12, 9))   # fixed: the drill recency window must not age the pack


def good():
    with open(os.path.join(HERE, "fixtures", "good_plan.json")) as f:
        return copy.deepcopy(json.load(f))


def codes(plan):
    return {f["code"] for f in _lint(plan)}


def test_a_plan_with_no_store_named_checkpoints_is_flagged():
    p = good()
    for s in p["stores"]:
        if s.get("name") == "checkpoints":
            s["name"] = "state"
    assert "checkpoint_store_missing" in codes(p)
    assert "checkpoint_store_missing" not in codes(good())


def test_a_store_with_no_write_region_is_flagged():
    p = good()
    p["stores"][0]["write_regions"] = []
    assert "store_no_writer" in codes(p)
    assert "store_no_writer" not in codes(good())
