# Regression tests for the code-review findings on M3.2 (R-M2M3A-37 to 39).
import signal

import pytest

from alerts import quality_drift
from fixtures import incident_run, span
from trace_metrics import per_request

RULES = {"cost": {"warn": 1.0, "page": 2.0}}


class Timeout(Exception):
    pass


@pytest.fixture
def two_second_alarm():
    def boom(*_):
        raise Timeout()
    old = signal.signal(signal.SIGALRM, boom)
    signal.alarm(2)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, old)


def self_parent_spans():
    return [span("t", "i", None, "claude_code.interaction", 0, 100),
            span("t", "x", "x", "claude_code.llm_request", 0, 10, cost_usd=0.1, input_tokens=1, output_tokens=1)]


# --- R-M2M3A-37 --------------------------------------------------------------------------------




def test_two_traces_with_colliding_span_ids_give_two_rows():
    second = [dict(s, trace_id="inc2") for s in incident_run()]  # same span ids, different trace
    rows = per_request(incident_run() + second)
    assert len(rows) == 2 and {r["trace_id"] for r in rows} == {"inc", "inc2"}




# --- R-M2M3A-38 --------------------------------------------------------------------------------


def test_a_drop_of_exactly_the_threshold_is_drift():
    assert quality_drift([0.6] * 5 + [0.55] * 5, 5, 0.05)["drifting"] is True






# --- R-M2M3A-39 --------------------------------------------------------------------------------




