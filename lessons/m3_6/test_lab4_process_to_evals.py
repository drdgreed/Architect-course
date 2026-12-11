"""Acceptance tests, M3.6 Lab 4. Eval cases derived from a rule table, not invented."""
import process_to_evals as p


def cases():
    return p.derive_cases()


def test_every_case_cites_a_rule():
    for c in cases():
        assert c["source_rule"] in p.RULES


def test_every_rule_is_covered():
    assert {c["source_rule"] for c in cases()} == set(p.RULES)


def test_window_boundary_is_tested_on_both_sides():
    days = {c["days"] for c in cases() if c["source_rule"] == "R1"}
    assert {29, 30, 31} <= days


def test_amount_boundary_is_tested_on_both_sides():
    amts = {c["amount_usd"] for c in cases() if c["source_rule"] == "R3"}
    assert {49.99, 50.0, 50.01} <= amts


def test_defect_by_window_grid_is_complete():
    grid = {(c["days"] <= 30, c["defective"]) for c in cases()}
    assert grid == {(True, True), (True, False), (False, True), (False, False)}


def test_expected_values_come_from_the_oracle():
    for c in cases():
        assert c["expected"] == p.decide(c["days"], c["defective"], c["amount_usd"])


def test_boundary_outcomes_are_what_the_policy_says():
    assert p.decide(30, False, 10)["outcome"] == "standard_return"
    assert p.decide(31, False, 10)["outcome"] == "decline"
    assert p.decide(31, True, 10)["needs_human"] is True
    assert p.decide(10, False, 50.0)["needs_human"] is False
    assert p.decide(10, False, 50.01)["needs_human"] is True


def test_case_ids_unique():
    ids = [c["case_id"] for c in cases()]
    assert len(ids) == len(set(ids))
