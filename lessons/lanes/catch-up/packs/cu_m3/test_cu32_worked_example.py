"""CU-3.2 worked example: the script in examples/ must show what the primer says it shows."""
import importlib.util
import os


def load():
    path = os.path.join(os.environ["CU_EXAMPLES"], "worked_failure.py")
    spec = importlib.util.spec_from_file_location("worked_failure", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_retry_without_a_key_refunds_twice():
    r = load().scenario_retry_without_idempotency()
    assert r["refunds_made"] == 2 and r["calls"] == 2 and r["waits"] == [0.5]


def test_retry_with_a_key_refunds_once():
    r = load().scenario_retry_with_idempotency()
    assert r["refunds_made"] == 1 and r["calls"] == 2


def test_a_breaker_cuts_calls_to_a_dead_tool():
    m = load()
    assert m.scenario_dead_tool(False)["tool_calls"] == 15
    with_breaker = m.scenario_dead_tool(True)
    assert with_breaker["tool_calls"] == 3 and with_breaker["breaker"] == "open"


def test_checkpoint_scenario_skips_finished_steps():
    r = load().scenario_checkpoint()
    assert r["first_run"] == ["a", "b"] and r["second_run"] == ["c", "d"]


def test_breaker_goes_half_open_after_the_reset_time_and_closes_on_success():
    m = load()
    t = [0.0]
    b = m.Breaker(threshold=2, reset_after=30.0, clock=lambda: t[0])

    def fail():
        raise m.Timeout("down")

    for _ in range(2):
        try:
            b.call(fail)
        except m.Timeout:
            pass
    assert b.state == "open"
    t[0] = 29.9
    assert b.state == "open"
    t[0] = 30.0
    assert b.state == "half_open"
    assert b.call(lambda: "fine") == "fine" and b.state == "closed"


# R-LA-09, R-LA-20, R-LA-21
def test_a_default_breaker_works_without_an_injected_clock():
    m = load()
    b = m.Breaker(threshold=2)

    def dead():
        raise m.Timeout("x")

    for _ in range(2):
        try:
            b.call(dead)
        except m.Timeout:
            pass
    assert b.state == "open"


def test_the_fake_bank_rejects_a_reused_key_with_different_parameters():
    import pytest
    m = load()
    bank = m.Bank()
    tool = m.FlakyRefundTool(bank, lose_reply_on=())
    tool("O1", 10.0, idempotency_key="k")
    with pytest.raises(ValueError):
        tool("O2", 20.0, idempotency_key="k")
    assert bank.refunds == [("O1", 10.0)]


def test_retry_handles_more_attempts_than_delays_and_rejects_zero():
    import pytest
    m = load()
    calls = []

    def always():
        calls.append(1)
        raise m.Timeout("x")

    with pytest.raises(m.Timeout):
        m.retry(always, attempts=6)
    assert len(calls) == 6
    with pytest.raises(ValueError):
        m.retry(always, attempts=0)


def test_the_checkpoint_survives_a_crash_in_the_middle_of_a_write(tmp_path, monkeypatch):
    m = load()
    path = str(tmp_path / "ck.json")
    m._run([("a", lambda: "A")], path)
    real_dump = m.json.dump

    def broken(obj, fh, *a, **k):
        fh.write("{")
        raise OSError("disk full")

    monkeypatch.setattr(m.json, "dump", broken)
    try:
        m._run([("a", lambda: "A"), ("b", lambda: "B")], path)
    except OSError:
        pass
    monkeypatch.setattr(m.json, "dump", real_dump)
    assert m.json.load(open(path)) == {"a": "A"}
