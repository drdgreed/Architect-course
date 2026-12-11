"""CU-3.1 acceptance tests: reading a trace as a tree of spans."""
import os
import subprocess
import sys

import pytest

from span_reader import children, depth, duration_ms, path_to, render_tree, root, self_time_ms, slowest_span

MS = 1_000_000


def span(sid, parent, name, start_ms, end_ms, status="ok", **attrs):
    return {"trace_id": "t1", "span_id": sid, "parent_span_id": parent, "name": name,
            "start_ns": start_ms * MS, "end_ns": end_ms * MS, "status": status, "attributes": attrs}


# One request: the model thinks, calls a tool that fails, retries, then answers.
TRACE = [
    span("s1", None, "claude_code.interaction", 0, 1000),
    span("s2", "s1", "claude_code.llm_request", 0, 300, input_tokens=900, output_tokens=40),
    span("s3", "s1", "claude_code.tool", 300, 500, status="error", tool_name="lookup_order"),
    span("s4", "s1", "claude_code.tool", 500, 600, tool_name="lookup_order"),
    span("s5", "s1", "claude_code.llm_request", 600, 1000, input_tokens=1100, output_tokens=120),
]


def test_duration_is_in_milliseconds():
    assert duration_ms(TRACE[1]) == 300.0


def test_root_is_the_span_with_no_parent():
    assert root(TRACE)["span_id"] == "s1"


def test_root_needs_exactly_one_candidate():
    with pytest.raises(ValueError):
        root(TRACE[1:])
    with pytest.raises(ValueError):
        root(TRACE + [span("s9", None, "claude_code.interaction", 0, 1)])


def test_children_come_back_in_start_order_even_if_listed_out_of_order():
    shuffled = [TRACE[0], TRACE[4], TRACE[2], TRACE[1], TRACE[3]]
    assert [c["span_id"] for c in children(shuffled, "s1")] == ["s2", "s3", "s4", "s5"]
    assert children(TRACE, "s2") == []


def test_path_to_lists_names_from_the_root_down():
    nested = TRACE + [span("s6", "s3", "claude_code.tool.execution", 310, 480)]
    assert path_to(nested, "s6") == ["claude_code.interaction", "claude_code.tool", "claude_code.tool.execution"]
    assert path_to(nested, "s1") == ["claude_code.interaction"]


def test_depth_counts_levels_below_the_root():
    nested = TRACE + [span("s6", "s3", "claude_code.tool.execution", 310, 480)]
    assert (depth(nested, "s1"), depth(nested, "s3"), depth(nested, "s6")) == (0, 1, 2)


def test_an_unknown_span_id_is_a_key_error():
    with pytest.raises(KeyError):
        path_to(TRACE, "nope")


def test_a_cycle_in_the_parent_links_raises_instead_of_looping_forever():
    # Run in a child process with a timeout, so a missing guard fails this test instead of hanging the suite.
    code = (
        "from span_reader import path_to\n"
        "bad = [{'span_id': 'a', 'parent_span_id': 'b', 'name': 'x'}, {'span_id': 'b', 'parent_span_id': 'a', 'name': 'y'}]\n"
        "try:\n"
        "    path_to(bad, 'a')\n"
        "except ValueError:\n"
        "    raise SystemExit(0)\n"
        "raise SystemExit(3)\n"
    )
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    try:
        r = subprocess.run([sys.executable, "-c", code], env=env, timeout=5)
    except subprocess.TimeoutExpired:
        pytest.fail("path_to looped forever on a cycle; guard against it and raise ValueError")
    assert r.returncode == 0


def test_self_time_is_duration_minus_direct_children():
    assert self_time_ms(TRACE, "s1") == 1000 - (300 + 200 + 100 + 400)  # the children fill the request
    gappy = [span("r", None, "root", 0, 1000), span("c", "r", "child", 100, 300)]
    assert self_time_ms(gappy, "r") == 800.0


def test_self_time_never_goes_below_zero():
    overlap = [span("r", None, "root", 0, 100), span("a", "r", "a", 0, 100), span("b", "r", "b", 0, 100)]
    assert self_time_ms(overlap, "r") == 0.0


def test_slowest_span_overall_and_by_name():
    assert slowest_span(TRACE) == "s1"
    assert slowest_span(TRACE, name="claude_code.llm_request") == "s5"
    assert slowest_span(TRACE, name="claude_code.tool") == "s3"
    assert slowest_span(TRACE, name="no.such.span") is None


def test_a_tie_for_slowest_goes_to_the_earlier_span():
    tie = [span("r", None, "root", 0, 500), span("a", "r", "a", 0, 100), span("b", "r", "b", 200, 300)]
    assert slowest_span(tie, name=None) == "r"
    assert slowest_span([s for s in tie if s["span_id"] != "r"]) == "a"


def test_render_tree_indents_children_and_shows_duration_and_status():
    nested = TRACE + [span("s6", "s3", "claude_code.tool.execution", 310, 480, status="error")]
    assert render_tree(nested) == [
        "claude_code.interaction (1000 ms, ok)",
        "  claude_code.llm_request (300 ms, ok)",
        "  claude_code.tool (200 ms, error)",
        "    claude_code.tool.execution (170 ms, error)",
        "  claude_code.tool (100 ms, ok)",
        "  claude_code.llm_request (400 ms, ok)",
    ]


def test_self_time_of_parallel_children_uses_the_union_not_the_sum():
    # R-LA-07: two parallel 80 ms tool calls inside a 100 ms parent leave 20 ms of the parent's own time.
    par = [span("r", None, "root", 0, 100), span("a", "r", "a", 10, 90), span("b", "r", "b", 10, 90)]
    assert self_time_ms(par, "r") == 20.0
    partial = [span("r", None, "root", 0, 100), span("a", "r", "a", 0, 60), span("b", "r", "b", 40, 100)]
    assert self_time_ms(partial, "r") == 0.0
    apart = [span("r", None, "root", 0, 100), span("a", "r", "a", 0, 30), span("b", "r", "b", 50, 70)]
    assert self_time_ms(apart, "r") == 50.0


# R2-lanes-a-08: a span whose parent is missing is shown, marked, not dropped.
def test_render_tree_shows_a_span_whose_parent_was_dropped():
    spans = [span("r", None, "root", 0, 1000), span("c", "lost", "failed_call", 10, 90, status="error")]
    lines = render_tree(spans)
    assert lines[0] == "root (1000 ms, ok)"
    assert "(orphan: parent lost is not in the trace)" in lines
    assert "  failed_call (80 ms, error)" in lines
