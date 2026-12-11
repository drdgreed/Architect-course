"""CU-1.3 acceptance tests: accuracy, confusion matrices, precision and recall, golden sets. Offline."""
import json
import os

import pytest

from metrics import accuracy, confusion_matrix, kind_counts, mean_retrieval, precision_recall, retrieval_scores

D = os.environ["CU_DATA_DIR"]


def load(name):
    with open(os.path.join(D, name)) as f:
        return [json.loads(line) for line in f if line.strip()]


ROWS = load("mini_returns.jsonl")
GOLD = load("mini_golden.jsonl")
R, E, I = "REFUND_ELIGIBLE", "EXCHANGE_ONLY", "INSUFFICIENT_INFO"


def test_accuracy_on_the_worked_dataset():
    assert accuracy(ROWS) == pytest.approx(8 / 12)


def test_accuracy_of_nothing_is_zero_not_an_error():
    assert accuracy([]) == 0.0


def test_accuracy_ignores_the_correct_field_and_uses_expected_and_got():
    rows = [{"expected": "A", "got": "A", "correct": False}, {"expected": "A", "got": "B", "correct": True}]
    assert accuracy(rows) == 0.5


def test_confusion_matrix_counts():
    m = confusion_matrix(ROWS)
    assert m[R] == {R: 3, E: 1, I: 0}
    assert m[E] == {R: 1, E: 2, I: 1}
    assert m[I] == {R: 1, E: 0, I: 3}


def test_confusion_matrix_total_equals_rows_and_diagonal_equals_correct():
    m = confusion_matrix(ROWS)
    assert sum(sum(r.values()) for r in m.values()) == len(ROWS)
    assert sum(m[k][k] for k in m) == sum(1 for r in ROWS if r["expected"] == r["got"])


def test_confusion_matrix_has_zero_cells_and_a_column_for_labels_only_seen_as_got():
    rows = [{"expected": "A", "got": "UNPARSEABLE"}, {"expected": "A", "got": "A"}]
    m = confusion_matrix(rows)
    assert m["A"]["UNPARSEABLE"] == 1
    assert m["UNPARSEABLE"]["A"] == 0


def test_confusion_matrix_accepts_an_explicit_label_order():
    m = confusion_matrix(ROWS, labels=[I, E, R])
    assert list(m) == [I, E, R] and list(m[I]) == [I, E, R]


@pytest.mark.parametrize("label,p,r", [(R, 3 / 5, 3 / 4), (E, 2 / 3, 2 / 4), (I, 3 / 4, 3 / 4)])
def test_precision_and_recall_per_label(label, p, r):
    got_p, got_r = precision_recall(ROWS, label)
    assert got_p == pytest.approx(p) and got_r == pytest.approx(r)


def test_precision_is_zero_when_the_label_is_never_predicted():
    rows = [{"expected": "A", "got": "B"}, {"expected": "B", "got": "B"}]
    assert precision_recall(rows, "A") == (0.0, 0.0)


def test_recall_is_zero_when_the_label_never_occurs():
    rows = [{"expected": "B", "got": "A"}]
    assert precision_recall(rows, "A") == (0.0, 0.0)


def test_accuracy_can_look_fine_while_a_rare_label_is_never_found():
    rows = [{"expected": "common", "got": "common"}] * 18 + [{"expected": "rare", "got": "common"}] * 2
    assert accuracy(rows) == pytest.approx(0.9)
    assert precision_recall(rows, "rare")[1] == 0.0


def test_retrieval_scores_per_item():
    assert retrieval_scores(["a", "b", "c"], ["a"]) == pytest.approx((1 / 3, 1.0))
    assert retrieval_scores(["a"], ["a", "b"]) == pytest.approx((1.0, 0.5))
    assert retrieval_scores(["x"], ["a"]) == (0.0, 0.0)


def test_retrieval_scores_use_distinct_ids():
    assert retrieval_scores(["a", "a", "b"], ["a"]) == pytest.approx((0.5, 1.0))


def test_retrieval_of_nothing_has_zero_precision():
    assert retrieval_scores([], ["a"]) == (0.0, 0.0)


def test_retrieval_scores_refuse_an_item_with_no_relevant_ids():
    with pytest.raises(ValueError):
        retrieval_scores(["a"], [])


def test_mean_retrieval_skips_the_adversarial_item():
    p, r = mean_retrieval(GOLD)
    assert p == pytest.approx((1 / 3 + 1 / 2 + 1 + 0) / 4)
    assert r == pytest.approx((1 + 1 + 0.5 + 0) / 4)


def test_kind_counts():
    assert kind_counts(GOLD) == {"happy": 3, "edge": 1, "adversarial": 1}


def test_a_label_outside_the_given_labels_raises_a_clear_error_not_a_keyerror():
    # R-LA-25: a model can answer outside the enum. The error names the label.
    rows = [{"expected": "a", "got": "OTHERWORD"}]
    with pytest.raises(ValueError, match="OTHERWORD"):
        confusion_matrix(rows, labels=["a", "b"])
