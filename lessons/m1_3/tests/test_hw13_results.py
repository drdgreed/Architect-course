"""HW-1.3 self-check: the shape of hw13_results.jsonl (structure only; a person grades the answers).

Reads the file named by HW13_RESULTS (default ./hw13_results.jsonl). Each line is a JSON object with the keys
question (str), answer (str), sources (list of str, at least one) and retrieved_chunks (list), and there are 10 lines.
To see a green run, set HW13_RESULTS=tests/sample_hw13_results.jsonl (illustrative content, not a real run).
"""
import json
import os
from pathlib import Path

import pytest

PATH = Path(os.environ.get("HW13_RESULTS", "hw13_results.jsonl"))


@pytest.fixture(scope="module")
def rows():
    if not PATH.exists():
        pytest.fail("Results not found at %s. Run your pipeline, or set HW13_RESULTS." % PATH)
    return [json.loads(line) for line in PATH.read_text().splitlines() if line.strip()]


def test_ten_questions_answered(rows):
    assert len(rows) == 10
    assert len({r["question"] for r in rows}) == 10


def test_every_row_has_the_four_keys_with_the_right_types(rows):
    for r in rows:
        assert isinstance(r["question"], str) and r["question"]
        assert isinstance(r["answer"], str) and r["answer"]
        assert isinstance(r["sources"], list)
        assert isinstance(r["retrieved_chunks"], list)


def test_every_answer_cites_at_least_one_source(rows):
    assert all(r["sources"] and all(isinstance(x, str) and x for x in r["sources"]) for r in rows)
