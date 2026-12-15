# Acceptance tests for ST-3.3: a checkpoint-store abstraction with two backends and crash-and-resume.
# Reads checkpoint_store.py and durable_runner.py from LAB_DIR; uses the provided durable_fakes.py.
import itertools
import os

import pytest

import checkpoint_store as cps
import durable_fakes as df
import durable_runner as dr


def make_file(tmp_path):
    return cps.FileStore(str(tmp_path / "cp"))


def make_sqlite(tmp_path):
    return cps.SqliteStore(str(tmp_path / "cp.db"))


FACTORIES = {"file": make_file, "sqlite": make_sqlite}


@pytest.fixture(params=sorted(FACTORIES))
def backend(request, tmp_path):
    """Returns open(): a fresh store object over the same storage, which is what a restarted process sees."""
    return lambda: FACTORIES[request.param](tmp_path), request.param, tmp_path


# --- the store contract, run against both backends -----------------------------------------------

def test_a_missing_run_loads_as_none(backend):
    open_, _, _ = backend
    assert open_().load("nope") is None


def test_save_then_load_round_trips_step_state_and_done(backend):
    open_, _, _ = backend
    s = open_()
    s.save("r1", 1, {"a": [1, 2], "b": {"c": "d"}})
    cp = s.load("r1")
    assert (cp.run_id, cp.step, cp.state, cp.done) == ("r1", 1, {"a": [1, 2], "b": {"c": "d"}}, False)


def test_state_survives_a_restart(backend):
    open_, _, _ = backend
    open_().save("r1", 2, {"x": 1})
    assert open_().load("r1").state == {"x": 1}


def test_the_returned_state_is_a_copy(backend):
    open_, _, _ = backend
    s = open_()
    s.save("r1", 1, {"x": [1]})
    s.load("r1").state["x"].append(2)
    assert s.load("r1").state == {"x": [1]}


def test_steps_must_move_forward(backend):
    open_, _, _ = backend
    s = open_()
    s.save("r1", 2, {})
    for bad in (2, 1):
        with pytest.raises(cps.StaleCheckpoint):
            s.save("r1", bad, {})


def test_expected_step_is_a_compare_and_set(backend):
    open_, _, _ = backend
    s = open_()
    s.save("r1", 1, {"v": "a"}, expected_step=0)
    with pytest.raises(cps.StaleCheckpoint):
        s.save("r1", 2, {"v": "b"}, expected_step=0)        # a second worker that read the old step
    assert s.load("r1").state == {"v": "a"}
    s.save("r1", 2, {"v": "b"}, expected_step=1)


def test_a_state_that_cannot_be_serialized_keeps_the_old_checkpoint(backend):
    open_, _, _ = backend
    s = open_()
    s.save("r1", 1, {"ok": True})
    with pytest.raises(TypeError):
        s.save("r1", 2, {"bad": object()})
    assert s.load("r1").step == 1 and s.load("r1").state == {"ok": True}


def test_done_runs_leave_the_incomplete_list(backend):
    open_, _, _ = backend
    s = open_()
    s.save("b", 1, {})
    s.save("a", 1, {})
    s.save("c", 1, {})
    s.save("c", 2, {}, done=True)
    assert s.incomplete() == ["a", "b"] and open_().incomplete() == ["a", "b"]


@pytest.mark.parametrize("bad", ["../escape", "a/b", "", "x" * 65, "sp ace", ".."])
def test_unsafe_run_ids_are_rejected(backend, bad):
    open_, _, _ = backend
    with pytest.raises(ValueError):
        open_().save(bad, 1, {})


def test_a_damaged_checkpoint_raises_instead_of_looking_like_a_new_run(backend):
    open_, kind, tmp_path = backend
    open_().save("r1", 1, {"x": 1})
    if kind == "file":
        for name in os.listdir(str(tmp_path / "cp")):
            with open(str(tmp_path / "cp" / name), "w") as f:
                f.write("{not json")
    else:
        with open(str(tmp_path / "cp.db"), "wb") as f:
            f.write(b"this is not a database" * 50)
    with pytest.raises(cps.CorruptCheckpoint):
        open_().load("r1")


def test_a_leftover_temp_file_from_a_crash_is_ignored_by_the_file_store(tmp_path):
    s = make_file(tmp_path)
    s.save("r1", 1, {"x": 1})
    with open(str(tmp_path / "cp" / "r1.json.tmp"), "w") as f:
        f.write('{"half written')
    assert make_file(tmp_path).load("r1").state == {"x": 1} and make_file(tmp_path).incomplete() == ["r1"]


# --- the runner ------------------------------------------------------------------------------------

def test_an_uninterrupted_run_applies_each_effect_once_and_finishes(backend):
    open_, _, _ = backend
    ledger = df.EffectLedger()
    out = dr.run("run-1", df.make_steps(ledger), df.INITIAL, open_())
    assert out["refunded"] and out["notified"] and out["order_total"] == 42.0
    assert set(ledger.applied) == {"run-1:refund", "run-1:notify"} and ledger.attempts == 2
    cp = open_().load("run-1")
    assert cp.done and cp.step == 4


def test_a_finished_run_is_not_executed_again(backend):
    open_, _, _ = backend
    ledger = df.EffectLedger()
    dr.run("run-1", df.make_steps(ledger), df.INITIAL, open_())
    out = dr.run("run-1", df.make_steps(ledger), df.INITIAL, open_())
    assert ledger.attempts == 2 and out["notified"]


CRASH_POINTS = list(itertools.product([1, 2, 3, 4], ["before", "after"]))


@pytest.mark.parametrize("on_save,when", CRASH_POINTS)
def test_a_crash_at_any_checkpoint_boundary_resumes_to_the_same_result_with_each_effect_once(backend, on_save, when):
    open_, _, _ = backend
    expected_ledger = df.EffectLedger()
    expected = dr.run("ref", df.make_steps(expected_ledger), df.INITIAL, cps.FileStore(os.path.join(str(backend[2]), "ref")))
    ledger = df.EffectLedger()                       # the outside world survives the crash
    with pytest.raises(df.SimulatedCrash):
        dr.run("run-1", df.make_steps(ledger), df.INITIAL, df.CrashingStore(open_(), on_save, when))
    out = dr.run("run-1", df.make_steps(ledger), df.INITIAL, open_())   # a new process opens the store again
    assert out == expected
    assert sorted(ledger.applied) == ["run-1:notify", "run-1:refund"]
    assert [v for k, v in sorted(ledger.applied.items())] == [v for k, v in sorted(expected_ledger.applied.items())]


def test_a_crash_after_the_effect_but_before_the_checkpoint_repeats_the_step_and_the_ledger_dedupes_it(backend):
    open_, _, _ = backend
    ledger = df.EffectLedger()
    with pytest.raises(df.SimulatedCrash):
        dr.run("run-1", df.make_steps(ledger), df.INITIAL, df.CrashingStore(open_(), 3, "before"))   # refund done, not saved
    assert ledger.attempts == 1
    dr.run("run-1", df.make_steps(ledger), df.INITIAL, open_())
    assert ledger.attempts == 3                      # refund tried again, notify once
    assert len(ledger.applied) == 2                  # but the refund landed exactly once


def test_resume_skips_steps_that_were_already_checkpointed(backend):
    open_, _, _ = backend
    ledger, seen = df.EffectLedger(), []
    steps = [df.Step(s.name, (lambda f, n: lambda st, ctx: (seen.append(n), f(st, ctx))[1])(s.fn, s.name)) for s in df.make_steps(ledger)]
    with pytest.raises(df.SimulatedCrash):
        dr.run("run-1", steps, df.INITIAL, df.CrashingStore(open_(), 2, "after"))
    seen.clear()
    dr.run("run-1", steps, df.INITIAL, open_())
    assert seen == ["refund", "notify"]


def test_two_crashes_in_a_row_still_converge(backend):
    open_, _, _ = backend
    ledger = df.EffectLedger()
    for on_save in (2, 1):                           # the second attempt crashes at its own first save (global step 3)
        with pytest.raises(df.SimulatedCrash):
            dr.run("run-1", df.make_steps(ledger), df.INITIAL, df.CrashingStore(open_(), on_save, "after"))
    out = dr.run("run-1", df.make_steps(ledger), df.INITIAL, open_())
    assert out["notified"] and sorted(ledger.applied) == ["run-1:notify", "run-1:refund"]


def test_the_idempotency_key_is_stable_per_run_and_step(backend):
    open_, _, _ = backend
    keys = []
    steps = [df.Step("only", lambda st, ctx: (keys.append(ctx.key), st)[1])]
    dr.run("run-A", steps, {}, open_())
    dr.run("run-B", steps, {}, open_())
    assert keys == ["run-A:only", "run-B:only"]


def test_resuming_with_a_different_workflow_is_refused(backend):
    open_, _, _ = backend
    ledger = df.EffectLedger()
    with pytest.raises(df.SimulatedCrash):
        dr.run("run-1", df.make_steps(ledger), df.INITIAL, df.CrashingStore(open_(), 2, "after"))
    changed = df.make_steps(ledger)[:-1] + [df.Step("notify_v2", lambda st, ctx: st)]
    with pytest.raises(dr.WorkflowChanged):
        dr.run("run-1", changed, df.INITIAL, open_())


def test_a_damaged_checkpoint_stops_the_run_and_does_not_repeat_effects(tmp_path):
    ledger = df.EffectLedger()
    with pytest.raises(df.SimulatedCrash):
        dr.run("run-1", df.make_steps(ledger), df.INITIAL, df.CrashingStore(make_file(tmp_path), 3, "after"))
    attempts = ledger.attempts
    for name in os.listdir(str(tmp_path / "cp")):
        with open(str(tmp_path / "cp" / name), "w") as f:
            f.write("garbage")
    with pytest.raises(cps.CorruptCheckpoint):
        dr.run("run-1", df.make_steps(ledger), df.INITIAL, make_file(tmp_path))
    assert ledger.attempts == attempts


def test_duplicate_step_names_are_rejected(backend):
    open_, _, _ = backend
    s = df.Step("same", lambda st, ctx: st)
    with pytest.raises(ValueError):
        dr.run("run-1", [s, s], {}, open_())


def test_the_runner_saves_with_expected_step_so_a_stale_runner_is_refused(backend):
    open_, _, _ = backend
    store = open_()
    store.save("run-1", 1, {"_workflow": ["plan"], "data": {}}, expected_step=0)
    with pytest.raises(cps.StaleCheckpoint):
        store.save("run-1", 2, {"_workflow": ["plan"], "data": {}}, expected_step=0)


def test_resume_all_finishes_every_incomplete_run(backend):
    open_, _, _ = backend
    ledger = df.EffectLedger()
    for rid in ("run-1", "run-2"):
        with pytest.raises(df.SimulatedCrash):
            dr.run(rid, df.make_steps(ledger), df.INITIAL, df.CrashingStore(open_(), 2, "after"))
    out = dr.resume_all(open_(), {rid: (df.make_steps(ledger), df.INITIAL) for rid in ("run-1", "run-2")})
    assert sorted(out) == ["run-1", "run-2"] and open_().incomplete() == []
    assert sorted(ledger.applied) == ["run-1:notify", "run-1:refund", "run-2:notify", "run-2:refund"]


def test_every_checkpoint_the_runner_writes_carries_the_expected_step(backend):
    open_, _, _ = backend

    class Spy(object):
        def __init__(self, inner):
            self.inner, self.seen = inner, []

        def save(self, run_id, step, state, expected_step=None, done=False):
            self.seen.append((step, expected_step, done))
            self.inner.save(run_id, step, state, expected_step=expected_step, done=done)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    spy = Spy(open_())
    dr.run("run-1", df.make_steps(df.EffectLedger()), df.INITIAL, spy)
    assert spy.seen == [(1, 0, False), (2, 1, False), (3, 2, False), (4, 3, True)]


# ---- review fixes (R-lanesb-25..31) ------------------------------------------------------------------
import threading  # noqa: E402


@pytest.mark.parametrize("round_", range(10))
def test_two_writers_with_the_same_expected_step_cannot_both_succeed(backend, round_):
    open_, _, _ = backend
    s = open_()
    barrier = threading.Barrier(2)
    outcomes = []

    def writer(tag):
        barrier.wait()
        try:
            s.save("r1", 1, {"v": tag}, expected_step=0)
            outcomes.append(("ok", tag))
        except cps.StaleCheckpoint:
            outcomes.append(("stale", tag))
        except Exception as e:  # noqa: BLE001 - any other error type is the bug this test exists to catch
            outcomes.append((type(e).__name__, tag))

    ts = [threading.Thread(target=writer, args=(t,)) for t in "ab"]
    for t in ts:
        t.start()
    for t in ts:
        t.join(5)
    kinds = sorted(k for k, _ in outcomes)
    assert kinds == ["ok", "stale"], outcomes
    winner = [t for k, t in outcomes if k == "ok"][0]
    assert s.load("r1").state == {"v": winner}




@pytest.mark.parametrize("step", ["2", 1.5, True, None, -1])
def test_a_bad_step_is_a_value_error_and_leaves_the_store_usable(backend, step):
    open_, _, _ = backend
    s = open_()
    with pytest.raises(ValueError):
        s.save("r1", step, {})
    s.save("r1", 1, {"ok": 1})                    # same store object still writes
    open_().save("r2", 1, {"ok": 1})              # and so does a second connection (no open write transaction)
    assert s.load("r1").step == 1






def test_ids_that_differ_only_by_case_are_different_runs_in_both_backends(backend):
    open_, _, _ = backend
    s = open_()
    s.save("Run-1", 1, {"who": "upper"}, done=True)
    assert s.load("run-1") is None
    s.save("run-1", 1, {"who": "lower"})
    assert s.load("Run-1").state == {"who": "upper"} and s.load("run-1").state == {"who": "lower"}
    assert open_().incomplete() == ["run-1"]


def test_a_done_run_cannot_be_reopened_by_a_later_save(backend):
    open_, _, _ = backend
    s = open_()
    s.save("r1", 1, {}, done=True)
    with pytest.raises(cps.StaleCheckpoint):
        s.save("r1", 2, {})
    assert s.load("r1").done is True


def test_step_zero_is_allowed_once_as_the_started_record(backend):
    open_, _, _ = backend
    s = open_()
    s.begin("r1", {"initial": 1})
    assert s.load("r1").step == 0 and s.incomplete() == ["r1"]
    with pytest.raises(cps.StaleCheckpoint):
        s.begin("r1", {"initial": 2})
    s.save("r1", 1, {"x": 1}, expected_step=0)




def test_a_state_with_a_non_string_key_is_refused_not_silently_changed(backend):
    open_, _, _ = backend
    steps = [df.Step("first", lambda st, ctx: {"k": {1: "x"}})]
    with pytest.raises(TypeError):
        dr.run("r1", steps, {}, open_())


def test_tuples_become_lists_the_same_way_with_and_without_a_crash(backend):
    open_, _, _ = backend
    seen = []
    steps = [df.Step("first", lambda st, ctx: {"t": (1, 2), "n": {"a": 1}}),
             df.Step("second", lambda st, ctx: (seen.append(st), dict(st, done=True))[1])]
    dr.run("plain", steps, {}, open_())
    with pytest.raises(df.SimulatedCrash):
        dr.run("crashed", steps, {}, df.CrashingStore(open_(), 1, "after"))
    dr.run("crashed", steps, {}, open_())
    assert len(seen) == 2 and seen[0] == seen[1] == {"t": [1, 2], "n": {"a": 1}}


def test_a_crash_during_the_first_step_leaves_the_run_on_record_and_resume_all_finishes_it(backend):
    open_, _, _ = backend
    ledger = df.EffectLedger()
    steps = df.make_steps(ledger)

    boom = [df.Step("plan", lambda st, ctx: (_ for _ in ()).throw(df.SimulatedCrash("during step 1")))] + steps[1:]
    with pytest.raises(df.SimulatedCrash):
        dr.run("run-1", boom, df.INITIAL, open_())
    assert open_().incomplete() == ["run-1"]                    # was [] before: the run had vanished
    out = dr.resume_all(open_(), {"run-1": (steps, df.INITIAL)})
    assert out["run-1"]["notified"] is True and sorted(ledger.applied) == ["run-1:notify", "run-1:refund"]




def test_one_damaged_file_is_reported_by_incomplete_for_a_person_to_clear(tmp_path):
    s = make_file(tmp_path)
    s.save("r1", 1, {})
    s.save("r2", 1, {})
    victim = sorted(n for n in os.listdir(str(tmp_path / "cp")) if n.endswith(".json"))[0]
    with open(str(tmp_path / "cp" / victim), "w") as f:
        f.write("{broken")
    with pytest.raises(cps.CorruptCheckpoint):
        make_file(tmp_path).incomplete()


# --- round 2 ---------------------------------------------------------------------------------------------------





