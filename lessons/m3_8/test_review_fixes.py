"""Regression tests for review findings R-m3b-07, -13, -20, -27, -30 and R-CFG-02 (M3.8). Static and fake-driven:
no Docker, no SDK, no network."""
import datetime as dt
import importlib.util
import os
import re
import sys
import types
from types import SimpleNamespace as NS

import pytest

from conftest import LAB_DIR
from fakes import FakeClient
from test_lab3_container import merged_networks, read, service_block


def _live():
    p = os.path.join(LAB_DIR, "compose.live.yaml")
    if not os.path.exists(p):
        pytest.skip("no compose.live.yaml: offline default")
    return open(p).read()


# R-m3b-07: the live-override check must see the agent service
def test_the_agent_block_is_found_and_the_egress_network_is_caught():
    live = _live()
    assert "HTTPS_PROXY" in service_block(live, "coc-agent")
    assert "egress_net" in service_block(live, "egress-proxy")
    mutated = live.replace("      - egress-proxy\n", "      - egress-proxy\n    networks:\n      - egress_net\n", 1)
    assert "egress_net" in service_block(mutated, "coc-agent")
    assert merged_networks(read("compose.yaml"), mutated, "coc-agent") == ["agent_net", "egress_net"]


# R-CFG-02: every path squid writes must sit on a tmpfs of the read-only proxy container
def test_squid_writes_only_under_the_proxy_tmpfs_mounts():
    live = _live()
    proxy = service_block(live, "egress-proxy")
    assert re.search(r"^\s*read_only:\s*true", proxy, re.M)
    mounts = [m.split(":")[0] for m in re.findall(r"^\s*-\s*(/\S+)", proxy[proxy.index("tmpfs:"):], re.M)]
    conf = open(os.path.join(LAB_DIR, "egress-proxy", "squid.conf"), encoding="utf-8").read()
    paths = re.findall(r"^(?:pid_filename|cache_log|coredump_dir)\s+(/\S+)", conf, re.M)
    paths += re.findall(r"^access_log\s+stdio:(/\S+)", conf, re.M)
    assert paths, "no absolute paths found in squid.conf"
    for path in paths:
        assert any(path == m or path.startswith(m + "/") for m in mounts), "%s is not on a tmpfs %s" % (path, mounts)


def test_the_old_pid_path_would_have_been_caught():
    mounts = ["/var/run", "/var/log/squid", "/var/spool/squid"]
    assert not any("/tmp/squid.pid".startswith(m + "/") for m in mounts)


# R-m3b-13
def test_batches_are_rejected_under_a_zdr_requirement():
    import surface_selector as s
    r = s.select_surface(["batches"], zdr=True)
    assert r["eligible"] == [] and r["deciding_constraint"] == "zdr+batches"
    assert s.select_surface(["batches"], zdr=False)["eligible"]


# R-m3b-27
def test_a_deprecated_model_past_its_retirement_date_is_broken():
    import lifecycle as L
    after = dt.date.fromisoformat(L.SNAP["claude-opus-4-5-20251101"]["retire_on"]) + dt.timedelta(days=1)
    assert L.action_for("claude-opus-4-5-20251101", after) == "broken_migrate_now"


def test_empty_or_mismatched_scores_are_an_error_not_a_zero_division():
    import lifecycle as L
    with pytest.raises(ValueError):
        L.regression_decision({}, {})
    with pytest.raises(ValueError):
        L.regression_decision({"a": 0.9}, {"b": 0.9})
    with pytest.raises(ValueError):
        L.regression_decision({"a": 0.9}, {"a": float("nan")})


def test_a_drop_equal_to_the_tolerance_is_not_a_regression_despite_float_noise():
    import lifecycle as L
    assert L.regression_decision({"a": 0.90}, {"a": 0.88}, tolerance=0.02) != "retune_prompts"


# R-m3b-30
def test_agent_is_archived_when_environment_creation_fails():
    import ma_session as m

    class Boom(FakeClient):
        def __init__(self):
            super().__init__()

            def fail(**kw):
                raise RuntimeError("env failed")
            self.beta.environments.create = fail
    c = Boom()
    with pytest.raises(RuntimeError):
        m.run_session(c, "x")
    assert "agents.archive" in c.names()


def test_environment_is_deleted_and_an_unfinished_stream_is_an_error():
    import ma_session as m
    c = FakeClient()
    m.run_session(c, "x")
    assert "environments.delete" in c.names()
    silent = FakeClient(events=[NS(type="agent.message", content=[NS(type="text", text="a")])])
    with pytest.raises(RuntimeError):
        m.run_session(silent, "x")
    assert "sessions.delete" in silent.names() and "agents.archive" in silent.names()


# R-m3b-20 / R-CFG-21: the entrypoint, with a fake SDK
def _entrypoint(monkeypatch, messages):
    sdk = types.ModuleType("claude_agent_sdk")
    sdk.ClaudeAgentOptions = lambda **kw: NS(**kw)

    async def fake_query(prompt, options):
        for m in messages:
            yield m
    sdk.query = fake_query
    monkeypatch.setitem(sys.modules, "claude_agent_sdk", sdk)
    path = os.path.join(LAB_DIR, "entrypoint.py")
    spec = importlib.util.spec_from_file_location("entrypoint_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "run"):
        pytest.skip("entrypoint has no run() returning an exit code")
    monkeypatch.setenv("TASK_PROMPT", "hello")
    return mod


class ResultMessage:
    def __init__(self, subtype="success", is_error=False):
        self.subtype, self.is_error = subtype, is_error


def test_exit_code_follows_the_result(monkeypatch):
    assert _entrypoint(monkeypatch, [ResultMessage()]).run() == 0
    assert _entrypoint(monkeypatch, [ResultMessage("error_max_turns", True)]).run() == 1
    assert _entrypoint(monkeypatch, [ResultMessage("error_max_budget_usd")]).run() == 1
    assert _entrypoint(monkeypatch, [NS(text="no result")]).run() == 1


@pytest.mark.parametrize("name,value", [("COC_MAX_BUDGET_USD", "1000"), ("COC_MAX_BUDGET_USD", "inf"),
                                        ("COC_MAX_BUDGET_USD", "nan"), ("COC_MAX_TURNS", "100000"),
                                        ("COC_MAX_TURNS", "0"), ("COC_MAX_TURNS", "-3"),
                                        ("COC_MAX_TURNS", "abc")])
def test_caps_from_the_environment_cannot_be_raised_or_disabled(monkeypatch, name, value):
    mod = _entrypoint(monkeypatch, [ResultMessage()])
    monkeypatch.setenv(name, value)
    assert mod.run() == 2


def test_lower_caps_are_accepted(monkeypatch):
    mod = _entrypoint(monkeypatch, [ResultMessage()])
    monkeypatch.setenv("COC_MAX_TURNS", "5")
    monkeypatch.setenv("COC_MAX_BUDGET_USD", "0.25")
    assert mod.run() == 0


# R-CFG low: the agent runs under init, with a CPU limit and a bounded log
def test_compose_has_init_cpu_limit_and_a_log_size_cap():
    c = read("compose.yaml")
    assert re.search(r"^\s*init:\s*true", c, re.M)
    assert re.search(r"^\s*cpus:", c, re.M)
    assert "max-size" in c


# ---------------------------------------------------------------- round 2 ---
# R2-m3b-10
def test_an_sdk_value_error_is_a_failed_run_not_a_bad_setting(monkeypatch):
    mod = _entrypoint(monkeypatch, [])

    async def boom(prompt, options):
        raise ValueError("bad json from CLI")
        yield  # pragma: no cover
    mod.query = boom
    assert mod.run() == 1


def test_a_missing_task_prompt_is_a_bad_setting_not_a_traceback(monkeypatch):
    mod = _entrypoint(monkeypatch, [ResultMessage()])
    monkeypatch.delenv("TASK_PROMPT")
    assert mod.run() == 2
    monkeypatch.setenv("TASK_PROMPT", "   ")
    assert mod.run() == 2


# R2-m3b-24: the caps reach the SDK options, not just the file text
def test_the_validated_caps_are_passed_to_the_sdk_options(monkeypatch):
    seen = {}
    mod = _entrypoint(monkeypatch, [ResultMessage()])
    mod.ClaudeAgentOptions = lambda **kw: seen.update(kw) or NS(**kw)
    monkeypatch.setenv("COC_MAX_TURNS", "7")
    monkeypatch.setenv("COC_MAX_BUDGET_USD", "0.5")
    assert mod.run() == 0
    assert seen == {"max_turns": 7, "max_budget_usd": 0.5}


# R2-m3b-19
@pytest.mark.parametrize("bad", [True, 0.5, 12.5, "5", 0, 51])
def test_budget_must_be_a_whole_number_of_cents(bad):
    import ma_session as m
    with pytest.raises(ValueError):
        m.run_session(FakeClient(), "x", budget_cents=bad)


def test_a_session_that_never_stops_is_interrupted_and_read_to_idle():
    import ma_session as m
    ev = [NS(type="agent.message", content=[NS(type="text", text="x")]) for _ in range(5)]
    ev.append(NS(type="session.status_idle", stop_reason="interrupted"))
    c = FakeClient(events=ev)
    out = m.run_session(c, "x", max_events=2)
    sends = [x for x in c.calls if x[0] == "events.send"]
    assert any(x[2] == [{"type": "user.interrupt"}] for x in sends)
    assert out["stop_reason"] == "max_events"
    assert c.names().index("events.send") < c.names().index("sessions.delete")


def test_a_stalled_stream_is_stopped_by_the_wall_clock(monkeypatch):
    import ma_session as m
    t = iter([0.0, 0.0, 100.0, 100.0, 100.0, 100.0, 100.0])
    monkeypatch.setattr(m.time, "monotonic", lambda: next(t, 100.0))
    ev = [NS(type="agent.message", content=[NS(type="text", text="x")]) for _ in range(5)]
    ev.append(NS(type="session.status_idle", stop_reason="x"))
    out = m.run_session(FakeClient(events=ev), "x", max_events=1000, max_seconds=10)
    assert out["stop_reason"] == "max_seconds"


# R2-m3b-20
def test_lifecycle_rejects_nan_tolerance_and_runway():
    import lifecycle as lc
    base, cand = {"t": 0.9}, {"t": 0.5}
    assert lc.regression_decision(base, cand) != "pin"
    for kw in ({"tolerance": float("nan")}, {"runway_days": float("nan")}, {"tolerance": -1}):
        with pytest.raises(ValueError):
            lc.regression_decision(base, cand, **kw)


def test_unknown_surface_is_an_error_not_silently_unavailable():
    import runtime_selector as rs
    with pytest.raises(ValueError):
        rs.select_runtime("Bedrock")
    assert rs.select_runtime("bedrock")["choice"]
