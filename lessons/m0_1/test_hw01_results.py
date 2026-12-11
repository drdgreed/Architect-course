# Acceptance tests for HW-0.1. Point HW01_CSV at your results file (default hw01_results.csv).
# To see a green run first: HW01_CSV=lessons/m0_1/sample_hw01_results.csv pytest lessons/m0_1/test_hw01_results.py
import csv
import os
import pathlib
from collections import defaultdict

import pytest

PATH = pathlib.Path(os.environ.get("HW01_CSV", "hw01_results.csv"))
COLUMNS = {"prompt_type", "condition", "run", "response", "stop_reason", "output_tokens"}


@pytest.fixture(scope="module")
def rows():
    assert PATH.exists(), f"{PATH} not found"
    with PATH.open(newline="") as f:
        return list(csv.DictReader(f))


def test_columns_present(rows):
    assert COLUMNS <= set(rows[0].keys())


def test_thirty_rows(rows):
    assert len(rows) == 30, "3 prompt types x 2 conditions x 5 runs"


def test_every_cell_has_runs_one_to_five(rows):
    cells = defaultdict(set)
    for r in rows:
        cells[(r["prompt_type"], r["condition"])].add(int(r["run"]))
    assert {k[0] for k in cells} == {"factual", "creative", "ambiguous"}
    assert {k[1] for k in cells} == {"free_text", "constrained"}
    assert all(v == {1, 2, 3, 4, 5} for v in cells.values())


def test_no_empty_or_truncated_responses(rows):
    for r in rows:
        assert r["response"].strip(), "empty response recorded"
        assert r["stop_reason"] != "max_tokens", "a truncated response was recorded as a result"


def test_constrained_factual_answers_stay_inside_the_enum(rows):
    got = {r["response"].strip() for r in rows
           if r["prompt_type"] == "factual" and r["condition"] == "constrained"}
    assert got <= {"YES", "NO"}


def test_output_tokens_are_integers(rows):
    assert all(r["output_tokens"].isdigit() for r in rows)
