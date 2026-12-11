"""Lab 3 acceptance tests: context editing and compaction request shaping (offline).

Field names follow the Anthropic docs pages for context editing and compaction on demand.
"""
import pytest

cr = pytest.importorskip("context_requests", reason="context_requests.py not found in LAB_DIR")

BLOCK = {"type": "compaction", "content": "Summary: user is designing a recipe app.", "signature": "EuYBCkQY"}


def test_default_tool_clearing_edit():
    edits = cr.context_edits()["edits"]
    assert edits == [{"type": "clear_tool_uses_20250919",
                      "trigger": {"type": "input_tokens", "value": 100000},
                      "keep": {"type": "tool_uses", "value": 3}}]


def test_all_tool_clearing_options():
    e = cr.context_edits(trigger_input_tokens=30000, keep_tool_uses=5, clear_at_least_tokens=5000,
                         exclude_tools=["memory"], clear_tool_inputs=True)["edits"][0]
    assert e["trigger"]["value"] == 30000 and e["keep"]["value"] == 5
    assert e["clear_at_least"] == {"type": "input_tokens", "value": 5000}
    assert e["exclude_tools"] == ["memory"] and e["clear_tool_inputs"] is True


def test_memory_tool_results_can_be_protected_from_clearing():
    """Teaching point: if memory writes live in tool results, do not let context editing erase them."""
    e = cr.context_edits(exclude_tools=["memory"])["edits"][0]
    assert "memory" in e["exclude_tools"]


def test_thinking_edit_is_listed_first_when_combined():
    edits = cr.context_edits(keep_thinking_turns=2)["edits"]
    assert [x["type"] for x in edits] == ["clear_thinking_20251015", "clear_tool_uses_20250919"]
    assert edits[0]["keep"] == {"type": "thinking_turns", "value": 2}
    assert cr.context_edits(keep_thinking_turns="all")["edits"][0]["keep"] == "all"


@pytest.mark.parametrize("kw", [{"trigger_input_tokens": 0}, {"keep_tool_uses": -1}, {"keep_thinking_turns": 0}])
def test_bad_values_are_rejected(kw):
    with pytest.raises(ValueError):
        cr.context_edits(**kw)


def test_messages_request_carries_the_beta_header_only_when_editing():
    plain = cr.messages_request("m", [{"role": "user", "content": "hi"}], max_tokens=100)
    assert "betas" not in plain and "context_management" not in plain
    edited = cr.messages_request("m", [{"role": "user", "content": "hi"}], max_tokens=100, context=cr.context_edits())
    assert edited["betas"] == ["context-management-2025-06-27"]
    assert edited["context_management"]["edits"]


def test_compaction_request_shape():
    req = cr.compaction_request("m", [{"role": "user", "content": "hi"}], max_tokens=4000, system="s")
    assert req["compaction"] == {"type": "summarize"}
    assert req["betas"] == ["compact-2026-09-04"] and req["system"] == "s"


def test_compaction_request_refuses_a_dangling_tool_call():
    msgs = [{"role": "user", "content": "go"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "x", "input": {}}]}]
    with pytest.raises(ValueError):
        cr.compaction_request("m", msgs, max_tokens=4000)


@pytest.mark.parametrize("extra", [{"stop_sequences": ["x"]}, {"tool_choice": {"type": "any"}},
                                   {"tool_choice": {"type": "tool", "name": "x"}}, {"output_config": {"format": {}}}])
def test_compaction_request_refuses_parameters_the_api_rejects(extra):
    with pytest.raises(ValueError):
        cr.compaction_request("m", [{"role": "user", "content": "hi"}], max_tokens=4000, **extra)


def test_compaction_request_refuses_empty_history():
    with pytest.raises(ValueError):
        cr.compaction_request("m", [], max_tokens=4000)


def test_swap_puts_the_block_first_drops_summarized_messages_and_keeps_later_turns():
    later = [{"role": "assistant", "content": "arrived while summarizing"},
             {"role": "user", "content": "Now do Ingredient."}]
    hist = cr.swap_in_compaction([BLOCK], later)
    assert hist[0] == {"role": "assistant", "content": [BLOCK]}
    assert hist[0]["content"][0] is BLOCK or hist[0]["content"][0] == BLOCK  # signature untouched
    assert hist[1:] == later
    cr.validate_history(hist)


def test_swap_needs_exactly_one_block():
    with pytest.raises(ValueError):
        cr.swap_in_compaction([{"type": "text", "text": "no summary"}])
    with pytest.raises(ValueError):
        cr.swap_in_compaction([BLOCK, BLOCK])


def test_validate_history_catches_the_silent_mistakes():
    with pytest.raises(ValueError):      # block left out: Claude gets no summary
        cr.validate_history([{"role": "user", "content": "hi"}])
    with pytest.raises(ValueError):      # summarized messages still in front of the block
        cr.validate_history([{"role": "user", "content": "old"}, {"role": "assistant", "content": [BLOCK]}])
    with pytest.raises(ValueError):      # two blocks
        cr.validate_history([{"role": "assistant", "content": [BLOCK, BLOCK]}])
