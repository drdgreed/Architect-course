"""Lab 4 acceptance tests: the Agent SDK rebuild. Offline: no SDK install or key needed.

classify_result() is tested with stand-in objects; the safety settings are checked statically
on the source, so a missing SDK does not hide a missing cap.
"""
import ast
import os
from types import SimpleNamespace as NS

import pytest

sdk_agent = pytest.importorskip("sdk_agent", reason="sdk_agent.py not found in LAB_DIR")
SRC = open(os.path.join(os.path.dirname(sdk_agent.__file__), "sdk_agent.py")).read()


def test_success_result_is_classified_with_answer_and_cost():
    r = sdk_agent.classify_result(NS(subtype="success", result="shipped", total_cost_usd=0.01,
                                     num_turns=2, session_id="s1"))
    assert r["ok"] is True and r["answer"] == "shipped" and r["cost_usd"] == 0.01


@pytest.mark.parametrize("subtype", ["error_max_turns", "error_max_budget_usd", "error_during_execution",
                                     "error_max_structured_output_retries"])
def test_error_results_report_no_answer(subtype):
    # the Python ResultMessage declares `result: str | None = None`: on error subtypes the field
    # exists and is None, so an unguarded read gives None (an empty answer), not AttributeError
    r = sdk_agent.classify_result(NS(subtype=subtype, result=None, total_cost_usd=0.2, num_turns=10, session_id="s"))
    assert r["ok"] is False and r["answer"] is None and r["stop"] == subtype


@pytest.mark.parametrize("subtype", ["error_max_turns", "error_during_execution"])
def test_error_results_never_surface_a_stray_result_text(subtype):
    r = sdk_agent.classify_result(NS(subtype=subtype, result="partial text", total_cost_usd=0.2,
                                     num_turns=10, session_id="s"))
    assert r["ok"] is False and r["answer"] is None


def test_cost_may_be_missing():
    r = sdk_agent.classify_result(NS(subtype="success", result="x", total_cost_usd=None, num_turns=1, session_id="s"))
    assert r["cost_usd"] is None


def _kw_values(name):
    vals = []
    for node in ast.walk(ast.parse(SRC)):
        if isinstance(node, ast.keyword) and node.arg == name:
            vals.append(node.value)
    return vals


def test_turn_and_budget_caps_are_set_and_sane():
    consts = {}
    for node in ast.walk(ast.parse(SRC)):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    consts[t.id] = node.value.value
    assert _kw_values("max_turns"), "max_turns is not passed to the options"
    assert _kw_values("max_budget_usd"), "max_budget_usd is not passed to the options"
    turns = [v for k, v in consts.items() if "TURN" in k.upper()]
    budget = [v for k, v in consts.items() if "BUDGET" in k.upper()]
    assert turns and all(1 <= t <= 15 for t in turns)
    assert budget and all(0 < b <= 0.5 for b in budget)


def test_no_unsafe_permission_mode():
    assert "bypassPermissions" not in SRC
    modes = [v.value for v in _kw_values("permission_mode") if isinstance(v, ast.Constant)]
    assert modes and set(modes) <= {"dontAsk", "default", "plan"}


def test_tool_access_is_an_explicit_allowlist():
    allowed = _kw_values("allowed_tools")
    assert allowed, "allowed_tools must be set"
    assert "Bash" not in SRC.replace("built-in", "")


def test_options_object_builds_when_the_sdk_is_installed():
    pytest.importorskip("claude_agent_sdk")
    opts = sdk_agent.build_options()
    assert opts.max_turns and opts.max_budget_usd
