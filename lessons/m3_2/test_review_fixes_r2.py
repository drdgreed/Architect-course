"""Round 2 regression tests for M3.2 (R2-lessons-m2-m3a-05, 17)."""
import pytest

from otel_config import validate_env
from trace_metrics import percentile

BASE = {"CLAUDE_CODE_ENABLE_TELEMETRY": "1", "OTEL_METRICS_EXPORTER": "otlp"}


@pytest.mark.parametrize("value", ["file:/tmp/bodies", "1", "true", "YES", "on", "file:./x"])
def test_raw_api_bodies_in_any_enabled_form_is_flagged(value):
    problems = validate_env(dict(BASE, OTEL_LOG_RAW_API_BODIES=value))
    assert any("OTEL_LOG_RAW_API_BODIES" in p for p in problems), value


@pytest.mark.parametrize("value", ["0", "false", "no", "off", "", None])
def test_raw_api_bodies_off_is_not_flagged(value):
    env = dict(BASE)
    if value is not None:
        env["OTEL_LOG_RAW_API_BODIES"] = value
    assert not any("RAW_API" in p for p in validate_env(env))


def test_the_other_content_flags_still_follow_their_own_rule():
    assert any("OTEL_LOG_USER_PROMPTS" in p for p in validate_env(dict(BASE, OTEL_LOG_USER_PROMPTS="1")))
    assert not any("OTEL_LOG_USER_PROMPTS" in p for p in validate_env(dict(BASE, OTEL_LOG_USER_PROMPTS="0")))
    assert validate_env(dict(BASE, OTEL_LOG_RAW_API_BODIES="file:/x"), allow_content=True) == []


@pytest.mark.parametrize("p", [101, 100.5, 0, -1, float("nan"), True, "95", None])
def test_percentile_rejects_a_p_outside_zero_to_one_hundred(p):
    with pytest.raises(ValueError):
        percentile([1, 2, 3], p)


def test_percentile_still_works_at_the_ends():
    assert percentile([1, 2, 3, 4], 100) == 4 and percentile([1, 2, 3, 4], 50) == 2 and percentile([5], 0.1) == 5
