"""Lab 3 acceptance tests: tool_choice handling and structured error results.

Contract:
  coc_tools/choice.py
    check_tool_choice(model, tool_choice, thinking=None) -> dict    (returns the choice if valid)
    serial(tool_choice=None) -> dict                                (adds disable_parallel_tool_use)
  coc_tools/errors.py
    error_result(tool_use_id, message, *, hint=None) -> dict         (a tool_result block with is_error True)
  run_agent(..., tool_choice=...) passes a checked tool_choice through to the request.

Sources: define-tools (tool_choice, forced-use restrictions), handle-tool-calls (is_error), parallel-tool-use.
"""
import pytest

from coc_tools.choice import check_tool_choice, serial
from coc_tools.errors import error_result
from coc_tools.loop import run_agent

# Models the define-tools page lists as rejecting forced tool use (any, tool) with a 400.
REJECTS_FORCED = ["claude-sonnet-5-5", "claude-opus-5-5"]


@pytest.mark.parametrize("model", REJECTS_FORCED)
@pytest.mark.parametrize("choice", [{"type": "any"}, {"type": "tool", "name": "x"}])
def test_forced_choice_is_refused_on_models_that_reject_it(model, choice):
    with pytest.raises(ValueError):
        check_tool_choice(model, choice)


@pytest.mark.parametrize("model", REJECTS_FORCED)
@pytest.mark.parametrize("choice", [{"type": "auto"}, {"type": "none"}])
def test_auto_and_none_are_always_allowed(model, choice):
    assert check_tool_choice(model, choice) == choice


def test_forced_choice_is_refused_with_manual_extended_thinking():
    with pytest.raises(ValueError):
        check_tool_choice("claude-haiku-5-5", {"type": "any"}, thinking={"type": "enabled", "budget_tokens": 2000})


def test_forced_choice_is_allowed_where_the_docs_allow_it():
    assert check_tool_choice("claude-haiku-5-5", {"type": "any"}) == {"type": "any"}
    forced = {"type": "tool", "name": "x"}
    assert check_tool_choice("claude-haiku-5-5", forced) == forced


def test_malformed_choices_are_rejected():
    for bad in ({"type": "tool"}, {"type": "sometimes"}, {}):
        with pytest.raises(ValueError):
            check_tool_choice("claude-haiku-5-5", bad)


def test_serial_sets_the_flag_inside_tool_choice_and_keeps_the_type():
    assert serial() == {"type": "auto", "disable_parallel_tool_use": True}
    assert serial({"type": "none"}) == {"type": "none", "disable_parallel_tool_use": True}


def test_error_result_shape_and_instructive_message():
    block = error_result("toolu_9", "Order ORD-1 not found.", hint="Order IDs look like ORD-10001.")
    assert block["type"] == "tool_result"
    assert block["tool_use_id"] == "toolu_9"
    assert block["is_error"] is True
    assert "ORD-1 not found" in block["content"]
    assert "ORD-10001" in block["content"]


def test_error_result_refuses_generic_messages():
    for vague in ("failed", "error", "", "Error"):
        with pytest.raises(ValueError):
            error_result("toolu_9", vague)


def test_loop_passes_a_checked_tool_choice_to_the_request(make_client, blocks):
    client = make_client([blocks.reply("end_turn", blocks.text("ok"))])
    run_agent(client, model="claude-sonnet-5-5", system="s", tools=[], registry={},
              user_message="hi", tool_choice={"type": "auto"})
    assert client.calls[0]["tool_choice"] == {"type": "auto"}


def test_loop_refuses_a_forced_choice_before_calling_the_model(make_client, blocks):
    client = make_client([])
    with pytest.raises(ValueError):
        run_agent(client, model="claude-sonnet-5-5", system="s", tools=[], registry={},
                  user_message="hi", tool_choice={"type": "any"})
    assert client.calls == []
