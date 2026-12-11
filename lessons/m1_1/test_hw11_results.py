# Acceptance tests for HW-1.1. Point HW11_RESULTS and HW11_CONFUSION at your files.
# See a green run first:
#   HW11_RESULTS=sample_hw11_results.jsonl HW11_CONFUSION=sample_hw11_confusion.json pytest -q test_hw11_results.py
import json
import os
import pathlib
from collections import defaultdict

import pytest
from conftest import DATA
from evalkit import accuracy, confusion_matrix, load_jsonl

RESULTS = pathlib.Path(os.environ.get("HW11_RESULTS", "hw11_results.jsonl"))
CONF = pathlib.Path(os.environ.get("HW11_CONFUSION", "hw11_confusion.json"))
TRUTH = {d["id"]: d["expected"] for d in load_jsonl(os.path.join(DATA, "returns_30.jsonl"))}
IDS = set(TRUTH)


@pytest.fixture(scope="module")
def by_variant():
    assert RESULTS.exists(), f"{RESULTS} not found"
    out = defaultdict(list)
    for r in load_jsonl(RESULTS):
        out[r["variant"]].append(r)
    return out


def test_at_least_three_variants_each_run_on_all_30(by_variant):
    assert len(by_variant) >= 3
    for name, rows in by_variant.items():
        assert {r["id"] for r in rows} == IDS and len(rows) == 30, name


def test_correct_flag_matches_expected_and_got(by_variant):
    for rows in by_variant.values():
        for r in rows:
            assert r["correct"] == (r["expected"] == r["got"])


def test_expected_matches_the_dataset_not_the_learners_own_column(by_variant):
    # A harness that copies `got` into `expected` makes every row "correct". Compare with the dataset itself.
    for name, rows in by_variant.items():
        for r in rows:
            assert r["expected"] == TRUTH[r["id"]], f"{name}: expected for {r['id']} differs from the dataset"


def test_best_variant_reaches_75_percent(by_variant):
    assert max(accuracy(rows) for rows in by_variant.values()) >= 0.75


def test_confusion_matrices_match_the_results(by_variant):
    assert CONF.exists(), f"{CONF} not found"
    saved = json.loads(CONF.read_text())
    assert set(saved) == set(by_variant)
    for name, rows in by_variant.items():
        assert saved[name] == confusion_matrix(rows), f"confusion matrix for {name} does not match the rows"


def test_variants_differ(by_variant):
    seen = {tuple(r["got"] for r in sorted(rows, key=lambda r: r["id"])) for rows in by_variant.values()}
    assert len(seen) >= 2, "all variants produced identical answers: they do not differ meaningfully"
