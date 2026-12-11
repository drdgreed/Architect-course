"""CU-2.3 acceptance tests: reading timelines of parallel and sequential calls."""
import pytest

from timeline import in_request_order, overlapping, speedup, wall_clock_ms


def test_stages_add_and_parallel_calls_take_the_maximum():
    assert wall_clock_ms([[300, 500, 400], [200], [100, 150]]) == 850


def test_an_empty_stage_costs_nothing_and_no_stages_is_zero():
    assert wall_clock_ms([[250], []]) == 250 and wall_clock_ms([]) == 0


def test_three_sequential_calls_are_slower_than_the_same_three_in_parallel():
    assert wall_clock_ms([[400], [500], [300]]) > wall_clock_ms([[400, 500, 300]])


def test_overlapping_finds_pairs_that_ran_at_the_same_time():
    ev = [{"id": "b", "start": 0, "end": 100}, {"id": "a", "start": 50, "end": 150},
          {"id": "c", "start": 200, "end": 300}]
    assert overlapping(ev) == [("a", "b")]


def test_calls_that_only_touch_do_not_overlap():
    ev = [{"id": "a", "start": 0, "end": 100}, {"id": "b", "start": 100, "end": 200}]
    assert overlapping(ev) == []


def test_a_call_inside_another_overlaps_it():
    ev = [{"id": "outer", "start": 0, "end": 1000}, {"id": "inner", "start": 100, "end": 200}]
    assert overlapping(ev) == [("inner", "outer")]


def test_results_come_back_in_request_order_not_finish_order():
    finished = [{"id": "c", "value": 3}, {"id": "a", "value": 1}, {"id": "b", "value": 2}]
    assert in_request_order(finished, ["a", "b", "c"]) == [1, 2, 3]


def test_a_call_that_never_finished_is_none_in_its_slot():
    finished = [{"id": "a", "value": "x"}]
    assert in_request_order(finished, ["a", "b"]) == ["x", None]


def test_speedup_is_rounded_and_guards_zero():
    assert speedup(1200, 500) == 2.4
    with pytest.raises(ValueError):
        speedup(1200, 0)
