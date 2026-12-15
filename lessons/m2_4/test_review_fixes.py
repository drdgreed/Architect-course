"""Regression tests for the code-review findings on M2.4 (R-M2M3A-14 to 17)."""
import json

import pytest

from agent_tree_guards import validate_worker_result

hc = pytest.importorskip("handoff_chain", reason="handoff_chain.py not found in LAB_DIR")

SCHEMA = {"answer": str, "source": str}
AGENTS = {"a": {"description": "d", "prompt": "p", "tools": ["Read"], "model": "haiku", "maxTurns": 5}}




def test_benign_text_with_the_word_ignore_is_not_flagged():
    assert validate_worker_result({"answer": "You can ignore the delivery note.", "source": "x"}, SCHEMA) == []










def test_leftover_shared_file_is_not_visible_to_the_first_agent(tmp_path):
    path = tmp_path / "shared.json"
    path.write_text(json.dumps({"stale": "old"}))
    seen = {}

    def first(shared):
        seen.update(shared)
        return {"next": None, "writes": {}}
    hc.run_handoff({"first": first}, "first", str(path))
    assert seen == {}


def test_agent_returning_none_is_a_structured_error(tmp_path):
    out = hc.run_handoff({"a": lambda s: None}, "a", str(tmp_path / "s.json"))
    assert out["status"] == "error"


