"""Lab 3 acceptance tests: parallel sectioning and voting (offline, thread-safe fake)."""
import json
import threading

import pytest

from fakes_m23 import FnClient, prompt_of

p = pytest.importorskip("patterns", reason="patterns.py not found in LAB_DIR")


def test_sections_run_concurrently_and_results_are_keyed_by_name():
    barrier = threading.Barrier(3, timeout=2)   # all three calls must be in flight at once

    def fn(kw):
        barrier.wait()
        return "out:" + prompt_of(kw).split("TASK-")[1][:1]
    c = FnClient(fn)
    tasks = {"a": "TASK-A", "b": "TASK-B", "c": "TASK-C"}
    out = p.parallel_sections(c, "doc", tasks, model="m", max_workers=3)
    assert {k: v["output"] for k, v in out.items()} == {"a": "out:A", "b": "out:B", "c": "out:C"}
    assert all(v["ok"] for v in out.values())


def test_one_failing_section_does_not_lose_the_others():
    def fn(kw):
        return RuntimeError("rate limited") if "BAD" in prompt_of(kw) else "fine"
    out = p.parallel_sections(FnClient(fn), "doc", {"x": "GOOD", "y": "BAD"}, model="m")
    assert out["x"]["ok"] is True and out["y"]["ok"] is False and "rate limited" in out["y"]["error"]


def votes(*verdicts):
    it = iter(verdicts)
    lock = threading.Lock()

    def fn(kw):
        with lock:
            v = next(it)
        return v if v.startswith(("{", "I ")) or v == "" else json.dumps({"verdict": v})
    return FnClient(fn)


def test_majority_vote():
    out = p.vote(votes("yes", "no", "yes"), "text", "Is it unsafe?", model="m", n=3)
    assert out["decision"] is True and sorted(out["votes"]) == ["no", "yes", "yes"]
    assert p.vote(votes("no", "no", "yes"), "t", "q", model="m", n=3)["decision"] is False


def test_any_rule_blocks_on_a_single_positive_for_costly_false_negatives():
    assert p.vote(votes("no", "no", "yes"), "t", "q", model="m", n=3, rule="any")["decision"] is True
    assert p.vote(votes("no", "no", "no"), "t", "q", model="m", n=3, rule="any")["decision"] is False


def test_unparseable_votes_are_ignored_and_all_unparseable_means_no_decision():
    out = p.vote(votes("yes", "I think maybe", "yes"), "t", "q", model="m", n=3)
    assert out["decision"] is True and None in out["votes"]
    assert p.vote(votes("I do not know", "", "I am unsure"), "t", "q", model="m", n=3)["decision"] is None


def test_unknown_rule_is_rejected():
    with pytest.raises(ValueError):
        p.vote(votes("yes"), "t", "q", model="m", n=1, rule="plurality")
