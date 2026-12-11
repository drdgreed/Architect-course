# Acceptance tests for M3.2 Lab 1: telemetry environment for the Agent SDK.
import pytest

from otel_config import CONTENT_FLAGS, build_sdk_env, validate_env

EP = "http://localhost:4318"


def test_minimum_environment_for_all_three_signals():
    env = build_sdk_env(EP, "coc-agent")
    assert env["CLAUDE_CODE_ENABLE_TELEMETRY"] == "1"
    assert env["OTEL_METRICS_EXPORTER"] == env["OTEL_LOGS_EXPORTER"] == env["OTEL_TRACES_EXPORTER"] == "otlp"
    assert env["CLAUDE_CODE_ENHANCED_TELEMETRY_BETA"] == "1"
    assert env["OTEL_EXPORTER_OTLP_ENDPOINT"] == EP
    assert env["OTEL_SERVICE_NAME"] == "coc-agent"


def test_without_traces_the_beta_flag_and_trace_exporter_are_absent():
    env = build_sdk_env(EP, "coc-agent", traces=False)
    assert "OTEL_TRACES_EXPORTER" not in env and "CLAUDE_CODE_ENHANCED_TELEMETRY_BETA" not in env


def test_console_exporter_is_never_produced_and_is_flagged_if_present():
    env = build_sdk_env(EP, "x")
    assert "console" not in env.values()
    bad = dict(env, OTEL_LOGS_EXPORTER="console")
    assert any("stdout" in p for p in validate_env(bad))


def test_content_is_off_by_default_and_flagged_when_on():
    env = build_sdk_env(EP, "x")
    assert not any(k in env for k in CONTENT_FLAGS)
    assert validate_env(env) == []
    risky = build_sdk_env(EP, "x", content_flags=["OTEL_LOG_USER_PROMPTS"])
    assert any("OTEL_LOG_USER_PROMPTS" in p for p in validate_env(risky))
    assert validate_env(risky, allow_content=True) == []
    with pytest.raises(ValueError):
        build_sdk_env(EP, "x", content_flags=["OTEL_LOG_EVERYTHING"])


def test_end_user_attributes_are_percent_encoded():
    env = build_sdk_env(EP, "x", resource_attrs={"enduser.id": "a b,c=d", "tenant.id": "t1"})
    assert env["OTEL_RESOURCE_ATTRIBUTES"] == "enduser.id=a%20b%2Cc%3Dd,tenant.id=t1"


def test_fast_flush_shortens_all_three_intervals():
    env = build_sdk_env(EP, "x", fast_flush=True)
    assert {env[k] for k in ("OTEL_METRIC_EXPORT_INTERVAL", "OTEL_LOGS_EXPORT_INTERVAL", "OTEL_TRACES_EXPORT_INTERVAL")} == {"1000"}


def test_validator_catches_traces_without_the_beta_flag():
    env = build_sdk_env(EP, "x")
    del env["CLAUDE_CODE_ENHANCED_TELEMETRY_BETA"]
    assert any("BETA" in p for p in validate_env(env))
