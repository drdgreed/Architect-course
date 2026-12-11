"""Lab 5 acceptance tests: golden-set validation, a held-out split and the eval-in-CI gate.

Contract: rag/golden.py
  load_golden(path) -> list[dict]        validates every item; ValueError names the bad item id
        required: id, kind in {happy, edge, adversarial, multi_hop}, question; relevant_ids is a list of ids,
        non-empty unless kind == 'adversarial', where expect_refusal must be true.
  check_coverage(items, minimum=3) -> dict[kind, count]    ValueError naming kinds below `minimum`
  split_heldout(items, frac=0.3, seed=7) -> (dev, held_out)   deterministic, disjoint, stratified by kind
  gate(scores, baseline, min_scores, max_drop=0.03) -> list[str]
        One message per failure: a metric below its minimum, or below baseline by more than max_drop.
        Empty list means the change may ship. A metric missing from `scores` is a failure.
"""
import json
from pathlib import Path

import pytest

from rag.golden import check_coverage, gate, load_golden, split_heldout

SAMPLE = Path(__file__).resolve().parent.parent / "golden_sample.jsonl"


@pytest.fixture
def golden_path():
    if SAMPLE.exists():
        return SAMPLE
    return Path("golden_sample.jsonl")


def test_sample_loads_and_covers_all_four_kinds(golden_path):
    items = load_golden(golden_path)
    assert check_coverage(items, minimum=3) == {"happy": 3, "edge": 3, "adversarial": 3, "multi_hop": 3}


def test_invalid_items_are_rejected_by_id(tmp_path):
    p = tmp_path / "g.jsonl"
    p.write_text(json.dumps({"id": "bad1", "kind": "happy", "question": "q", "relevant_ids": []}))
    with pytest.raises(ValueError, match="bad1"):
        load_golden(p)
    p.write_text(json.dumps({"id": "bad2", "kind": "adversarial", "question": "q", "relevant_ids": []}))
    with pytest.raises(ValueError, match="bad2"):
        load_golden(p)
    p.write_text(json.dumps({"id": "bad3", "kind": "weird", "question": "q", "relevant_ids": ["a"]}))
    with pytest.raises(ValueError, match="bad3"):
        load_golden(p)


def test_coverage_names_the_thin_kinds(golden_path):
    items = [i for i in load_golden(golden_path) if i["kind"] != "multi_hop"]
    with pytest.raises(ValueError, match="multi_hop"):
        check_coverage(items, minimum=3)


def test_heldout_split_is_deterministic_disjoint_and_stratified(golden_path):
    items = load_golden(golden_path)
    dev, held = split_heldout(items, frac=0.34, seed=7)
    dev2, held2 = split_heldout(items, frac=0.34, seed=7)
    assert [i["id"] for i in held] == [i["id"] for i in held2]
    assert not {i["id"] for i in dev} & {i["id"] for i in held}
    assert len(dev) + len(held) == len(items)
    assert {i["kind"] for i in held} == {"happy", "edge", "adversarial", "multi_hop"}


def test_gate_passes_a_healthy_change():
    base = {"context_precision": 0.80, "context_recall": 0.70, "faithfulness": 0.90, "answer_relevancy": 0.85}
    new = {"context_precision": 0.86, "context_recall": 0.70, "faithfulness": 0.89, "answer_relevancy": 0.85}
    assert gate(new, base, {"faithfulness": 0.85}) == []


def test_gate_fails_on_a_floor_a_drop_and_a_missing_metric():
    base = {"context_precision": 0.80, "context_recall": 0.70, "faithfulness": 0.90}
    new = {"context_precision": 0.80, "context_recall": 0.60, "faithfulness": 0.80}
    msgs = gate(new, base, {"faithfulness": 0.85}, max_drop=0.03)
    joined = " ".join(msgs)
    assert "faithfulness" in joined and "context_recall" in joined
    assert len(msgs) >= 3        # faithfulness floor, faithfulness drop, recall drop
    missing = gate({"faithfulness": 0.9}, {"faithfulness": 0.9, "context_recall": 0.7}, {})
    assert any("context_recall" in m for m in missing)


def test_gate_ignores_the_run_size_n_in_a_saved_baseline():
    # R-M01-26: n is not a score. A baseline saved with "n": 25 must not flag a run of 20 questions.
    assert gate({"m": 0.7, "n": 20}, {"m": 0.7, "n": 25}, {}) == []
    assert gate({"m": 0.7}, {"m": 0.7, "n": 25}, {}) == []


def test_a_drop_of_exactly_the_limit_passes_whatever_the_floating_point_noise():
    for base in range(30, 100):
        b = base / 100
        assert gate({"m": b - 0.03}, {"m": b}, {}, max_drop=0.03) == [], b
    assert gate({"m": 0.29}, {"m": 0.33}, {}, max_drop=0.03) != []


def test_a_nan_or_non_numeric_score_fails_the_gate():
    assert gate({"m": float("nan")}, {"m": 0.7}, {})
    assert gate({"m": "0.9"}, {"m": 0.7}, {})
    assert gate({"m": float("nan")}, {}, {"m": 0.5})
    with pytest.raises(ValueError):
        gate({"m": 0.7}, {"m": 0.7}, {}, max_drop=float("nan"))


def test_a_multi_hop_item_must_need_two_different_ids(tmp_path):
    # R-M01-30: g12 was labelled multi_hop with one relevant id.
    p = tmp_path / "g.jsonl"
    p.write_text(json.dumps({"id": "m1", "kind": "multi_hop", "question": "q", "relevant_ids": ["a"]}))
    with pytest.raises(ValueError, match="m1"):
        load_golden(p)


def test_the_sample_multi_hop_items_each_need_two_sections(golden_path):
    for it in load_golden(golden_path):
        if it["kind"] == "multi_hop":
            assert len(set(it["relevant_ids"])) >= 2, it["id"]
