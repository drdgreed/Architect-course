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






