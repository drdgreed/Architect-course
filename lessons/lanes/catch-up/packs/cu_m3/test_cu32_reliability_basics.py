"""CU-3.2 acceptance tests: backoff, retry, idempotency and checkpoints. Nothing sleeps."""
import json
import os

import pytest

from reliability_basics import Once, RetryableError, backoff_delays, retry_call, run_steps


def test_backoff_doubles_and_has_no_wait_after_the_last_attempt():
    assert backoff_delays(4) == [0.5, 1.0, 2.0]
    assert backoff_delays(1) == []


def test_backoff_takes_base_factor_and_cap():
    assert backoff_delays(5, base=1.0, factor=3.0) == [1.0, 3.0, 9.0, 27.0]
    assert backoff_delays(5, base=1.0, factor=3.0, cap=5.0) == [1.0, 3.0, 5.0, 5.0]


def test_zero_attempts_is_rejected():
    with pytest.raises(ValueError):
        backoff_delays(0)


class Flaky:
    def __init__(self, fail_times, exc=RetryableError):
        self.fail_times, self.exc, self.calls = fail_times, exc, 0

    def __call__(self):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise self.exc("try again")
        return "ok"


def test_retry_succeeds_after_transient_failures_and_records_the_waits():
    f, waits = Flaky(2), []
    assert retry_call(f, attempts=3, sleep=waits.append) == "ok"
    assert f.calls == 3 and waits == [0.5, 1.0]


def test_retry_gives_up_after_the_last_attempt_and_raises_the_last_error():
    f, waits = Flaky(10), []
    with pytest.raises(RetryableError):
        retry_call(f, attempts=3, sleep=waits.append)
    assert f.calls == 3 and waits == [0.5, 1.0]  # no wait after the final failure


def test_a_non_retryable_error_is_raised_immediately():
    f, waits = Flaky(10, exc=ValueError), []
    with pytest.raises(ValueError):
        retry_call(f, attempts=5, sleep=waits.append)
    assert f.calls == 1 and waits == []


def test_once_runs_a_key_one_time_and_returns_the_stored_result():
    calls = []
    once = Once()
    assert once.run("req-1", lambda: calls.append(1) or "paid") == "paid"
    assert once.run("req-1", lambda: calls.append(1) or "paid again") == "paid"
    assert len(calls) == 1


def test_once_treats_different_keys_separately():
    once = Once()
    assert [once.run(k, lambda k=k: k.upper()) for k in ("a", "b")] == ["A", "B"]


def test_once_does_not_store_a_failed_call():
    once, attempts = Once(), []

    def flaky():
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("boom")
        return "fine"

    with pytest.raises(RuntimeError):
        once.run("k", flaky)
    assert once.run("k", flaky) == "fine"


def steps_with_log(log, fail_on=None):
    def mk(name):
        def fn():
            if name == fail_on:
                raise RuntimeError("crash in " + name)
            log.append(name)
            return name.upper()
        return name, fn
    return [mk(n) for n in "abcd"]


def test_run_steps_runs_everything_and_returns_results_by_name(tmp_path):
    log = []
    out = run_steps(steps_with_log(log), str(tmp_path / "ck.json"))
    assert out == {"a": "A", "b": "B", "c": "C", "d": "D"} and log == list("abcd")


def test_a_crash_keeps_the_finished_steps_and_a_rerun_skips_them(tmp_path):
    path, log = str(tmp_path / "ck.json"), []
    with pytest.raises(RuntimeError):
        run_steps(steps_with_log(log, fail_on="c"), path)
    assert json.load(open(path)) == {"a": "A", "b": "B"}
    run_steps(steps_with_log(log), path)
    assert log == ["a", "b", "c", "d"]  # a and b ran once, in the first attempt only


def test_a_finished_job_is_not_run_again(tmp_path):
    path, log = str(tmp_path / "ck.json"), []
    run_steps(steps_with_log(log), path)
    run_steps(steps_with_log(log), path)
    assert log == list("abcd")


def test_the_checkpoint_is_written_by_rename_so_no_temp_file_is_left(tmp_path):
    path = str(tmp_path / "ck.json")
    run_steps(steps_with_log([]), path)
    assert os.listdir(str(tmp_path)) == ["ck.json"]


# R-LA-10, R-LA-22
def test_retry_call_really_sleeps_by_default_and_passes_the_cap_through(monkeypatch):
    import reliability_basics
    waits = []
    monkeypatch.setattr(reliability_basics.time, "sleep", waits.append)
    calls = []

    def f():
        calls.append(1)
        if len(calls) < 4:
            raise RetryableError()
        return "ok"

    assert retry_call(f, attempts=4, base=1.0, factor=10.0, cap=5.0) == "ok"
    assert waits == [1.0, 5.0, 5.0]


def test_a_tuple_result_is_a_list_on_the_first_run_and_on_a_resumed_run(tmp_path):
    path = str(tmp_path / "ck.json")
    first = run_steps([("a", lambda: (1, 2))], path)
    again = run_steps([("a", lambda: (9, 9))], path)
    assert first == again == {"a": [1, 2]}


def test_a_checkpoint_from_another_input_is_ignored_when_a_run_key_is_given(tmp_path):
    path = str(tmp_path / "ck.json")
    run_steps([("a", lambda: "old")], path, run_key="input-1")
    out = run_steps([("a", lambda: "new")], path, run_key="input-2")
    assert out == {"a": "new"}


def test_two_threads_with_one_key_call_fn_once():
    import threading
    import time as _t
    once, calls = Once(), []

    def slow():
        calls.append(1)
        _t.sleep(0.05)
        return "r"

    threads = [threading.Thread(target=lambda: once.run("k", slow)) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(calls) == 1


# R2-lanes-a-18: check before running, reject duplicate and reserved step names, no up-front overflow.
def test_a_missing_checkpoint_folder_is_found_before_the_first_step_runs(tmp_path):
    ran = []
    with pytest.raises(FileNotFoundError):
        run_steps([("a", lambda: ran.append(1))], str(tmp_path / "nope" / "cp.json"))
    assert ran == []


@pytest.mark.parametrize("names", [["a", "a"], ["__run_key__"]])
def test_duplicate_and_reserved_step_names_are_refused(tmp_path, names):
    with pytest.raises(ValueError):
        run_steps([(n, lambda: 1) for n in names], str(tmp_path / "cp.json"))


def test_a_huge_attempts_value_does_not_overflow_before_the_first_call():
    calls = []
    assert retry_call(lambda: calls.append(1) or "ok", attempts=2000, sleep=lambda s: None) == "ok"
    assert backoff_delays(2000, cap=5.0)[-1] == 5.0
    with pytest.raises(ValueError):
        backoff_delays(2000)
