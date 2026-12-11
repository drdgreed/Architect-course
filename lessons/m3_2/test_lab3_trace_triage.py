# Acceptance tests for M3.2 Lab 3: reading traces to localize a failure.
import pytest

from fixtures import incident_run
from trace_triage import failing_tools, instrumentation_gaps, most_expensive_span, subagent_cost_share

SPANS = incident_run()


def test_most_expensive_llm_span_is_in_the_subagent_and_the_path_shows_it():
    top = most_expensive_span(SPANS)
    assert top["span_id"] == "sa-l1" and top["cost"] == pytest.approx(0.40)
    assert top["path"] == ["claude_code.interaction", "claude_code.tool", "claude_code.llm_request"]


def test_failing_tool_call_is_found_with_its_parent_chain():
    f = failing_tools(SPANS)
    assert [x["tool"] for x in f] == ["Bash"]
    assert f[0]["path"][:2] == ["claude_code.interaction", "claude_code.tool"]


def test_subagent_share_of_cost_is_about_ninety_seven_point_five_percent():
    assert subagent_cost_share(SPANS) == pytest.approx(0.78 / 0.80)


def test_no_agent_spans_means_zero_share():
    flat = [s for s in SPANS if not s["span_id"].startswith("sa-") and s["span_id"] != "agent"]
    assert subagent_cost_share(flat) == 0.0


def test_instrumentation_gaps_name_what_was_missing_for_each_failure_class():
    assert instrumentation_gaps("retrieval", ["llm_request_span"]) == ["retrieval_query", "retrieved_ids"]
    assert instrumentation_gaps("tool_or_subagent", ["tool_span", "tool_error_status", "subagent_nesting"]) == []
    with pytest.raises(ValueError):
        instrumentation_gaps("gremlins", [])
