# ST-0.3 acceptance tests: your check functions must pass the real function and kill every real mutant.
# Your file: my_late_fee_checks.py in LAB_DIR, holding functions named check_* that each take the function
# under test and assert on it. The pack runs them against the original and against the mutants.
import importlib

import pytest
from late_fee_target import EQUIVALENT, MUTANTS, mutant, original, run_checks, survivors


@pytest.fixture(scope="module")
def checks():
    mod = importlib.import_module("my_late_fee_checks")
    found = [getattr(mod, n) for n in sorted(dir(mod)) if n.startswith("check_") and callable(getattr(mod, n))]
    assert found, "no check_* functions found in my_late_fee_checks.py"
    return found


def test_the_original_passes_every_check(checks):
    assert run_checks(checks, original()) == []


def test_every_real_mutant_is_killed(checks):
    assert survivors(checks) == []


@pytest.mark.parametrize("name", [n for n, _, _ in EQUIVALENT])
def test_checks_do_not_fail_on_behaviour_preserving_changes(checks, name):
    assert run_checks(checks, mutant(name)) == []


def test_there_are_enough_small_checks(checks):
    assert len(checks) >= 6


# The tests below check the harness itself, so a wrong harness cannot pass a weak check set by accident.

def _weak(fn):
    assert fn(100000, 10) == 1500


def _crash_on_everything(fn):
    raise AssertionError("always fails")


def test_a_weak_check_set_leaves_survivors():
    s = survivors([_weak])
    assert "grace-boundary" in s and "hard-cap" in s and "negative-days" in s
    assert len(s) >= 6


def test_a_check_that_always_fails_kills_everything_but_is_caught_by_the_original_test():
    assert survivors([_crash_on_everything]) == []
    assert run_checks([_crash_on_everything], original()) == ["_crash_on_everything"]


def test_each_mutant_really_changes_behaviour_and_each_replacement_applies_once():
    fn = original()

    def behaviour(f, args):
        try:
            return f(*args)
        except ValueError:
            return "ValueError"

    grid = [(b, d) for b in (0, 1, 499, 10_000, 33_333, 50_017, 100_000, 1_000_000) for d in (-1, 0, 4, 5, 6, 29, 30, 31, 90)]
    for name, _, _ in MUTANTS:
        m = mutant(name)  # raises if the replacement text is not found exactly once
        assert any(behaviour(m, g) != behaviour(fn, g) for g in grid), "%s behaves like the original" % name
