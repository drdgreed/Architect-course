# Acceptance tests for M1.1 Lab 3: the harness core. Offline: the model call is faked.
import json
import os

import pytest
from conftest import DATA
from evalkit import LABELS, UNPARSEABLE, accuracy, confusion_matrix, extract_label, load_jsonl, run_eval, win_loss

DATASET = load_jsonl(os.path.join(DATA, "returns_30.jsonl"))


def test_dataset_shape():
    assert len(DATASET) == 30
    assert len({d["id"] for d in DATASET}) == 30
    assert {d["expected"] for d in DATASET} == set(LABELS)
    counts = {l: sum(d["expected"] == l for d in DATASET) for l in LABELS}
    assert min(counts.values()) >= 5, counts


@pytest.mark.parametrize("text,expected", [
    ("EXCHANGE_ONLY", "EXCHANGE_ONLY"),
    ("It could be REFUND_ELIGIBLE or EXCHANGE_ONLY.\nFinal: EXCHANGE_ONLY", "EXCHANGE_ONLY"),
    ("Considering EXCHANGE_ONLY first.\nFinal: REFUND_ELIGIBLE", "REFUND_ELIGIBLE"),
    ("I cannot tell.", UNPARSEABLE),
    ("", UNPARSEABLE),
    ("NOT_REFUND_ELIGIBLE_AT_ALL", UNPARSEABLE),  # a label inside a longer token is not a label
])
def test_extract_label_reads_the_last_standalone_label(text, expected):
    assert extract_label(text) == expected


def perfect_call(prompt):  # a fake model that "reads" the id out of the prompt
    for d in DATASET:
        if d["input"] in prompt:
            return d["expected"]
    return "???"


VARIANTS = {"a": lambda it: it["input"], "b": lambda it: "Q: " + it["input"], "c": lambda it: it["input"] + "!"}


def test_run_eval_scores_every_variant_on_every_item(tmp_path):
    out = tmp_path / "r.jsonl"
    rows = run_eval(DATASET, VARIANTS, perfect_call, out_path=str(out))
    assert len(rows) == 90 and accuracy(rows) == 1.0
    assert len(out.read_text().splitlines()) == 90
    assert set(json.loads(out.read_text().splitlines()[0])) == {"variant", "id", "expected", "got", "correct"}


def test_spend_guard_refuses_a_run_that_is_too_big():
    calls = []
    with pytest.raises(ValueError):
        run_eval(DATASET, VARIANTS, lambda p: calls.append(p) or "x", max_calls=89)
    assert calls == [], "the guard must trigger before any call is made"


def test_accuracy_of_nothing_is_zero_not_an_error():
    assert accuracy([]) == 0.0


def test_confusion_matrix_counts_and_totals():
    rows = [
        {"id": "1", "expected": "REFUND_ELIGIBLE", "got": "REFUND_ELIGIBLE", "correct": True},
        {"id": "2", "expected": "REFUND_ELIGIBLE", "got": "EXCHANGE_ONLY", "correct": False},
        {"id": "3", "expected": "EXCHANGE_ONLY", "got": UNPARSEABLE, "correct": False},
    ]
    m = confusion_matrix(rows)
    assert m["REFUND_ELIGIBLE"]["REFUND_ELIGIBLE"] == 1 and m["REFUND_ELIGIBLE"]["EXCHANGE_ONLY"] == 1
    assert m["EXCHANGE_ONLY"][UNPARSEABLE] == 1
    assert sum(sum(r.values()) for r in m.values()) == 3


def test_win_loss_by_id():
    a = [{"id": "1", "correct": True}, {"id": "2", "correct": True}, {"id": "3", "correct": False}]
    b = [{"id": "1", "correct": True}, {"id": "2", "correct": False}, {"id": "3", "correct": True}]
    assert win_loss(a, b) == {"a_wins": 1, "b_wins": 1, "ties": 1}


def test_final_line_beats_a_label_the_model_rejected():
    # R-M01-07: "(not REFUND_ELIGIBLE)" is the LAST label in the text, but it is the one the model ruled out.
    assert extract_label("Final: EXCHANGE_ONLY (not REFUND_ELIGIBLE)") == "EXCHANGE_ONLY"


def test_win_loss_refuses_runs_over_different_ids():
    with pytest.raises(ValueError):
        win_loss([{"id": "1", "correct": True}, {"id": "2", "correct": True}], [{"id": "1", "correct": True}])


def test_confusion_matrix_counts_an_unknown_answer_as_unparseable_and_rejects_an_unknown_expected_label():
    m = confusion_matrix([{"id": "1", "expected": "EXCHANGE_ONLY", "got": "MAYBE", "correct": False}])
    assert m["EXCHANGE_ONLY"][UNPARSEABLE] == 1
    with pytest.raises(ValueError):
        confusion_matrix([{"id": "1", "expected": "MAYBE", "got": "EXCHANGE_ONLY", "correct": False}])


def test_results_written_so_far_survive_a_failed_call(tmp_path):
    # R-M01-07: a crash at call 6 must not throw away the five results already paid for.
    out = tmp_path / "r.jsonl"
    state = {"n": 0}

    def flaky(prompt):
        state["n"] += 1
        if state["n"] == 6:
            raise RuntimeError("network down")
        return "EXCHANGE_ONLY"

    with pytest.raises(RuntimeError):
        run_eval(DATASET, {"a": lambda it: it["input"]}, flaky, out_path=str(out))
    assert len(out.read_text().splitlines()) == 5


@pytest.mark.parametrize("bad", [-1, True, 2.5, "9"])
def test_max_calls_must_be_a_sensible_whole_number(bad):
    with pytest.raises(ValueError):
        run_eval(DATASET, VARIANTS, lambda p: "x", max_calls=bad)


def test_boundary_items_are_decided_by_one_rule_of_the_policy():
    # R-M01-08: h13 has to say how long ago it was delivered (rule 3, damage after 60 days) and h19 must name a
    # defect that rule 1 lists (a cracked charger), so the ground truth is not itself a debate.
    by_id = {d["id"]: d for d in DATASET}
    assert "90 days ago" in by_id["h13"]["input"] and by_id["h13"]["expected"] == "EXCHANGE_ONLY"
    assert "cracked" in by_id["h19"]["input"] and by_id["h19"]["expected"] == "REFUND_ELIGIBLE"
