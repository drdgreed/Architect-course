"""Tests for support/seat_client.py. A fake `claude` script is the only `claude` on PATH; no login, network or model."""
import json
import os
import stat
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from support.seat_client import (SeatBudgetExceededError, SeatCallError, SeatClient, SeatConfigError,  # noqa: E402
                                 SeatResult, SeatRunCapError, scrub_env)

FAKE = '''#!%s
import json, os, sys, time
here = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(os.path.join(here, "scenario.json")))
with open(os.path.join(here, "calls.jsonl"), "a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(), "env": dict(os.environ)}) + "\\n")
if cfg.get("sleep"):
    time.sleep(cfg["sleep"])
sys.stdout.write(cfg["stdout"])
sys.stderr.write(cfg.get("stderr", ""))
sys.exit(cfg.get("exit", 0))
'''

GOOD = {"type": "result", "subtype": "success", "is_error": False, "result": "The answer.", "total_cost_usd": 0.09,
        "num_turns": 1, "stop_reason": "end_turn", "session_id": "s",
        "modelUsage": {"claude-haiku-x": {"costUSD": 0.001}, "claude-sonnet-x": {"costUSD": 0.08}},
        "usage": {"input_tokens": 12, "cache_creation_input_tokens": 3000, "cache_read_input_tokens": 29000, "output_tokens": 7}}


@pytest.fixture
def fake(tmp_path, monkeypatch):
    d = tmp_path / "bin"
    d.mkdir()
    exe = d / "claude"
    exe.write_text(FAKE % sys.executable)
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", str(d))          # only the fake can be found: a real claude is unreachable

    class F:
        def set(self, stdout=None, **kw):
            kw["stdout"] = stdout if isinstance(stdout, str) else json.dumps(stdout if stdout is not None else GOOD)
            (d / "scenario.json").write_text(json.dumps(kw))

        def calls(self):
            p = d / "calls.jsonl"
            return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
    f = F()
    f.set()
    return f


def good(**over):
    d = json.loads(json.dumps(GOOD))
    d.update(over)
    return d


def test_fake_is_the_claude_that_runs(fake):
    import shutil
    assert shutil.which("claude", path=os.environ["PATH"]) == os.path.join(os.environ["PATH"], "claude")
    SeatClient("m").complete("sys", "hi")
    assert len(fake.calls()) == 1                 # the call went to the fake, and PATH holds nothing else


def test_success_maps_fields(fake):
    r = SeatClient().complete("be brief", "hello", 50)
    assert isinstance(r, SeatResult)
    assert (r.text, r.input_tokens, r.output_tokens) == ("The answer.", 12, 7)
    assert (r.cache_creation_input_tokens, r.cache_read_input_tokens) == (3000, 29000)
    assert r.total_cost_usd == 0.09 and r.stop_reason == "end_turn"
    assert r.model == "claude-sonnet-x"           # the costliest entry in modelUsage


def test_command_line_is_the_documented_one(fake):
    SeatClient("claude-x", per_call_cap_usd=0.25).complete("SYS TEXT", "USER TEXT")
    c = fake.calls()[0]
    a = c["argv"]
    assert a[:2] == ["-p", "USER TEXT"]
    assert a[a.index("--system-prompt") + 1] == "SYS TEXT"
    assert a[a.index("--output-format") + 1] == "json" and a[a.index("--max-turns") + 1] == "1"
    assert a[a.index("--permission-mode") + 1] == "dontAsk"
    assert a[a.index("--allowedTools") + 1] == "" and a[a.index("--tools") + 1] == ""
    assert a[a.index("--max-budget-usd") + 1] == "0.25" and a[a.index("--model") + 1] == "claude-x"
    assert "--bare" not in a
    assert os.path.realpath(c["cwd"]) != os.path.realpath(os.getcwd())      # an empty temporary folder


def test_leading_dash_prompt_is_not_a_flag(fake):
    SeatClient().complete("s", "--help me")
    assert fake.calls()[0]["argv"][1].startswith("\n")


def test_child_environment_is_scrubbed(fake, monkeypatch):
    for k, v in {"CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli", "CLAUDE_CODE_SIMPLE": "1", "ANTHROPIC_API_KEY": "sk-x",
                 "ANTHROPIC_BASE_URL": "http://x", "ANTHROPIC_AUTH_TOKEN": "t", "KEEP_ME": "yes"}.items():
        monkeypatch.setenv(k, v)
    SeatClient().complete("s", "u")
    env = fake.calls()[0]["env"]
    assert not [k for k in env if k == "CLAUDECODE" or k.startswith(("CLAUDE_CODE_", "ANTHROPIC_"))]
    assert env["KEEP_ME"] == "yes" and "PATH" in env


def test_allow_api_key_default_is_false_and_true_passes_only_that_key(fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-x")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://x")
    monkeypatch.setenv("CLAUDECODE", "1")
    assert SeatClient().allow_api_key is False
    SeatClient(allow_api_key=True).complete("s", "u")
    env = fake.calls()[0]["env"]
    assert env["ANTHROPIC_API_KEY"] == "sk-x"
    assert "ANTHROPIC_BASE_URL" not in env and "CLAUDECODE" not in env
    assert "ANTHROPIC_API_KEY" not in scrub_env({"ANTHROPIC_API_KEY": "k"})


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf"), True, "1", None])
def test_caps_and_timeout_must_be_finite_and_positive(bad):
    for kw in ("per_call_cap_usd", "run_cap_usd", "timeout_s"):
        with pytest.raises(SeatConfigError):
            SeatClient(**{kw: bad})


def test_defaults():
    c = SeatClient()
    assert (c.per_call_cap_usd, c.run_cap_usd, c.timeout_s) == (0.50, 5.00, 120)


def test_run_cap_stops_before_the_next_call(fake):
    c = SeatClient(run_cap_usd=0.15)
    c.complete("s", "u")                         # 0.09
    c.complete("s", "u")                         # 0.18, now over the cap
    assert c.spent_usd == pytest.approx(0.18)
    with pytest.raises(SeatRunCapError):
        c.complete("s", "u")
    assert len(fake.calls()) == 2                # the third call was never launched


def test_budget_error_is_distinct_and_its_cost_counts(fake):
    fake.set({"type": "result", "subtype": "error_max_budget_usd", "is_error": True, "total_cost_usd": 0.06, "usage": {}})
    c = SeatClient(per_call_cap_usd=0.05)
    with pytest.raises(SeatBudgetExceededError):
        c.complete("s", "u")
    assert c.spent_usd == pytest.approx(0.06)
    assert issubclass(SeatBudgetExceededError, SeatCallError) and SeatBudgetExceededError is not SeatCallError


def test_failed_call_cost_counts_toward_run_cap(fake):
    fake.set(good(is_error=True, result="boom"))
    c = SeatClient()
    with pytest.raises(SeatCallError):
        c.complete("s", "u")
    assert c.spent_usd == pytest.approx(0.09)


def test_timeout_raises_and_is_charged_at_the_per_call_cap(fake):
    fake.set(sleep=5)
    c = SeatClient(timeout_s=0.3, per_call_cap_usd=0.4)
    t = time.time()
    with pytest.raises(SeatCallError, match="did not finish"):
        c.complete("s", "u")
    assert time.time() - t < 4 and c.spent_usd == pytest.approx(0.4)


@pytest.mark.parametrize("out", ["not json", "", "[1, 2]", "null"])
def test_bad_json_raises(fake, out):
    fake.set(out)
    with pytest.raises(SeatCallError, match="JSON"):
        SeatClient().complete("s", "u")


def test_nonzero_exit_raises_even_with_good_json(fake):
    fake.set(GOOD, exit=1, stderr="login expired")
    with pytest.raises(SeatCallError, match="status 1"):
        SeatClient().complete("s", "u")


@pytest.mark.parametrize("over", [{"result": ""}, {"result": "   "}, {"result": None}, {"result": 5}, {"is_error": True}])
def test_empty_or_error_reply_is_never_returned(fake, over):
    fake.set(good(**over))
    with pytest.raises(SeatCallError):
        SeatClient().complete("s", "u")


def test_missing_result_key_raises(fake):
    d = good()
    del d["result"]
    fake.set(d)
    with pytest.raises(SeatCallError):
        SeatClient().complete("s", "u")


@pytest.mark.parametrize("mutate", ["usage", "cost", "token"])
def test_missing_usage_or_cost_fails_closed(fake, mutate):
    d = good()
    if mutate == "usage":
        del d["usage"]
    elif mutate == "cost":
        del d["total_cost_usd"]
    else:
        d["usage"]["output_tokens"] = "7"
    fake.set(d)
    with pytest.raises(SeatCallError):
        SeatClient().complete("s", "u")


@pytest.mark.parametrize("kw", [{"temperature": 0.0}, {"temperature": 0.7}, {"top_p": 0.9}, {"top_k": 5}])
def test_sampling_parameters_are_rejected_before_any_call(fake, kw):
    with pytest.raises(SeatConfigError):
        SeatClient().complete("s", "u", **kw)
    assert fake.calls() == []


def test_missing_claude_is_a_config_error(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(SeatConfigError, match="not found"):
        SeatClient().complete("s", "u")


SCHEMA = {"type": "object", "properties": {"label": {"type": "string"}}, "required": ["label"]}


def test_json_schema_is_passed_to_argv(fake):
    fake.set(good(structured_output={"label": "a"}))
    SeatClient().complete("s", "u", json_schema=SCHEMA)
    a = fake.calls()[0]["argv"]
    assert json.loads(a[a.index("--json-schema") + 1]) == SCHEMA
    fake.set(good(structured_output={"label": "a"}))
    SeatClient().complete("s", "u", json_schema=json.dumps(SCHEMA))      # a JSON string works too
    assert "--json-schema" in fake.calls()[1]["argv"]


def test_no_schema_means_no_flag_and_no_parsed(fake):
    r = SeatClient().complete("s", "u")
    assert "--json-schema" not in fake.calls()[0]["argv"] and r.parsed is None


def test_parsed_object_from_structured_output(fake):
    fake.set(good(structured_output={"label": "a"}, result=""))
    r = SeatClient().complete("s", "u", json_schema=SCHEMA)
    assert r.parsed == {"label": "a"} and r.text.strip()


def test_parsed_falls_back_to_json_result(fake):
    fake.set(good(result='{"label": "b"}'))
    assert SeatClient().complete("s", "u", json_schema=SCHEMA).parsed == {"label": "b"}


@pytest.mark.parametrize("over", [{"result": "not json"}, {"structured_output": ["x"]}, {"result": "[1]"}])
def test_invalid_or_non_object_reply_raises(fake, over):
    fake.set(good(**over))
    with pytest.raises(SeatCallError):
        SeatClient().complete("s", "u", json_schema=SCHEMA)


def test_missing_required_key_raises(fake):
    fake.set(good(structured_output={"other": 1}))
    with pytest.raises(SeatCallError, match="label"):
        SeatClient().complete("s", "u", json_schema=SCHEMA)


@pytest.mark.parametrize("bad", [{"type": "array"}, {}, "", "{not json", "[]", {"properties": {}},
                                 {"type": "object", "required": "label"}, "x" * 30000])
def test_bad_schema_is_rejected_before_any_call(fake, bad):
    with pytest.raises(SeatConfigError):
        SeatClient().complete("s", "u", json_schema=bad)
    assert fake.calls() == []
