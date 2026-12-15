"""Round 2 regression tests for M3.2 (R2-lessons-m2-m3a-05, 17)."""
import pytest

from otel_config import validate_env
from trace_metrics import percentile

BASE = {"CLAUDE_CODE_ENABLE_TELEMETRY": "1", "OTEL_METRICS_EXPORTER": "otlp"}


@pytest.mark.parametrize("value", ["file:/tmp/bodies", "1", "true", "YES", "on", "file:./x"])
def test_raw_api_bodies_in_any_enabled_form_is_flagged(value):
    problems = validate_env(dict(BASE, OTEL_LOG_RAW_API_BODIES=value))
    assert any("OTEL_LOG_RAW_API_BODIES" in p for p in problems), value








def test_percentile_still_works_at_the_ends():
    assert percentile([1, 2, 3, 4], 100) == 4 and percentile([1, 2, 3, 4], 50) == 2 and percentile([5], 0.1) == 5
