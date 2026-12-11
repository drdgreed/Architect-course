"""Acceptance tests, M3.8 Lab 5. Offline. 'Today' is fixed so results are repeatable."""
import datetime as dt
import json
import os

import lifecycle as L

TODAY = dt.date(2026, 12, 9)


def test_pin_check_rejects_aliases_and_unknown_ids():
    assert L.check_pinned({"worker": "claude-sonnet-5-5", "router": "claude-haiku-5-5"}) == []
    assert len(L.check_pinned({"worker": "latest", "router": "", "judge": "claude-made-up"})) == 3


def test_retired_model_is_broken():
    assert L.action_for("claude-sonnet-4-5-20250929", TODAY) == "broken_migrate_now"


def test_deprecated_model_inside_notice_window_is_urgent():
    # retires 2027-01-22, 44 days after TODAY
    assert L.days_to_retirement("claude-opus-4-5-20251101", TODAY) == 44
    assert L.action_for("claude-opus-4-5-20251101", TODAY) == "migrate_urgent"


def test_deprecated_model_with_runway_is_planned():
    assert L.action_for("claude-opus-4-5-20251101", dt.date(2026, 11, 23)) == "migrate_planned"


def test_not_sooner_than_date_in_the_past_does_not_mean_retired():
    assert L.action_for("claude-haiku-4-5-20251001", TODAY) == "verify_status"


def test_near_term_not_sooner_than_date_triggers_planning():
    assert L.action_for("claude-opus-4-6", TODAY) == "plan_migration"


def test_far_off_date_means_pin_and_monitor():
    assert L.action_for("claude-sonnet-5-5", TODAY) == "pin_and_monitor"


B = {"faq": 0.90, "orders": 0.84, "adversarial": 0.70}


def test_candidate_equal_or_better_everywhere_is_adopted():
    assert L.regression_decision(B, {"faq": 0.91, "orders": 0.86, "adversarial": 0.74}, runway_days=100) == "adopt"


def test_no_gain_and_long_runway_means_stay_pinned():
    assert L.regression_decision(B, B, runway_days=400) == "pin"


def test_one_slice_regresses_means_retune_prompts():
    c = {"faq": 0.95, "orders": 0.92, "adversarial": 0.60}
    assert L.regression_decision(B, c) == "retune_prompts"


def test_overall_regression_with_runway_defers():
    c = {"faq": 0.80, "orders": 0.78, "adversarial": 0.66}
    assert L.regression_decision(B, c, runway_days=300) == "defer"


def test_overall_regression_with_no_runway_forces_prompt_work():
    c = {"faq": 0.80, "orders": 0.78, "adversarial": 0.66}
    assert L.regression_decision(B, c, runway_days=30) == "retune_prompts"


def test_stale_evals_mean_rebaseline_first():
    assert L.regression_decision(B, B, evals_stale=True) == "rebaseline"


def test_snapshot_is_dated():
    here = os.path.dirname(os.path.abspath(L.__file__))
    note = json.load(open(os.path.join(here, "lifecycle_snapshot.json")))["_note"]
    assert "2026-12-09" in note and "Re-check" in note
