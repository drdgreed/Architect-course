# Acceptance tests for M0.2 Lab 2. 2026-12-07 is a Monday, 2026-12-25 a Friday.
from datetime import date, datetime

import pytest
from business_days import business_days_between as bd

MON, FRI, SAT, NEXT_MON = date(2026, 12, 7), date(2026, 12, 11), date(2026, 12, 12), date(2026, 12, 14)


def test_same_day_is_zero():
    assert bd(MON, MON) == 0


def test_monday_to_friday_counts_four_because_end_is_exclusive():
    assert bd(MON, FRI) == 4


def test_a_full_week_is_five():
    assert bd(MON, NEXT_MON) == 5


def test_weekend_days_are_not_counted():
    assert bd(FRI, NEXT_MON) == 1  # only Friday


def test_start_on_saturday():
    assert bd(SAT, NEXT_MON) == 0


def test_holiday_inside_range_is_skipped():
    assert bd(MON, NEXT_MON, holidays=[date(2026, 12, 9)]) == 4


def test_holiday_on_a_weekend_changes_nothing():
    assert bd(MON, NEXT_MON, holidays=[SAT]) == 5


def test_duplicate_holidays_are_harmless():
    assert bd(MON, NEXT_MON, holidays=[date(2026, 12, 9), date(2026, 12, 9)]) == 4


def test_end_before_start_raises():
    with pytest.raises(ValueError):
        bd(NEXT_MON, MON)


def test_holidays_is_not_consumed_if_a_generator_is_passed_once():
    assert bd(MON, NEXT_MON, holidays=(d for d in [date(2026, 12, 9)])) == 4


def test_long_range_is_fast_enough():
    assert bd(date(2020, 1, 1), date(2030, 1, 1)) == 2609


def test_a_holiday_given_as_a_datetime_is_honoured():  # R2-lessons-m0-m1-11
    assert bd(date(2026, 12, 21), date(2026, 12, 29), [date(2026, 12, 25)]) == 5
    assert bd(date(2026, 12, 21), date(2026, 12, 29), [datetime(2026, 12, 25)]) == 5
