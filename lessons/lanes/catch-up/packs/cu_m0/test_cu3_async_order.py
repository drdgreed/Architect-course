# Acceptance tests for CU-0.3 reading exercise: your prediction of what async_order.py logs.
# The test runs the script, so no answer is stored in this file. Offline, about 0.2 seconds.
import os

import async_order

LAB_DIR = os.environ.get("CU_LAB_DIR", ".")


def read_lines(text):
    return [ln.strip().lower() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def first_difference(predicted, actual):
    """Return None if equal, else a message that names the position but not the answer."""
    for i, (p, a) in enumerate(zip(predicted, actual)):
        if p != a:
            return "line %d differs" % (i + 1)
    if len(predicted) != len(actual):
        return "you predicted %d lines but the program logs a different number" % len(predicted)
    return None


def test_prediction_matches_the_program():
    path = os.path.join(LAB_DIR, "predictions.txt")
    assert os.path.exists(path), "write predictions.txt first"
    predicted = read_lines(open(path).read())
    actual = [ln.lower() for ln in async_order.run()]
    assert first_difference(predicted, actual) is None, first_difference(predicted, actual)


def test_the_script_is_deterministic():
    assert async_order.run() == async_order.run()


def test_helper_reports_position_not_answer():
    assert first_difference(["a", "b", "c"], ["a", "x", "c"]) == "line 2 differs"
    assert first_difference(["a"], ["a", "b"]).startswith("you predicted 1 lines")
    assert first_difference(["a", "b"], ["a", "b"]) is None


def test_wrong_order_is_caught():
    actual = [ln.lower() for ln in async_order.run()]
    swapped = list(actual)
    swapped[2], swapped[3] = swapped[3], swapped[2]
    assert first_difference(swapped, actual) is not None


def test_comments_and_blank_lines_in_predictions_are_ignored():
    assert read_lines("# my guess\n\nStart A \n") == ["start a"]
