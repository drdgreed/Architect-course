"""Lab 1 acceptance tests: prompt chaining with a programmatic gate (offline)."""
import pytest

from fakes_m23 import ScriptClient, prompt_of

p = pytest.importorskip("patterns", reason="patterns.py not found in LAB_DIR")
STEPS = [{"name": "extract", "instruction": "Extract the customer's intent."},
         {"name": "draft", "instruction": "Draft a reply for this intent."},
         {"name": "check", "instruction": "Check the draft against the refund policy; return the final reply."}]


def test_each_step_sees_the_previous_output_in_order():
    c = ScriptClient(["INTENT: refund", "DRAFT: we can refund", "FINAL: refund approved"])
    out = p.prompt_chain(c, "I want my money back", STEPS, model="m")
    assert out["status"] == "ok" and out["final"] == "FINAL: refund approved"
    assert [o["step"] for o in out["outputs"]] == ["extract", "draft", "check"]
    assert "I want my money back" in prompt_of(c.calls[0])
    assert "INTENT: refund" in prompt_of(c.calls[1])
    assert "DRAFT: we can refund" in prompt_of(c.calls[2])
    assert "Extract the customer's intent." in prompt_of(c.calls[0])


def test_gate_stops_the_chain_and_saves_the_remaining_calls():
    c = ScriptClient(["not an intent at all"])
    out = p.prompt_chain(c, "hi", STEPS, model="m", gate=lambda step, o: step != "extract" or "INTENT" in o)
    assert out["status"] == "gate_failed" and out["failed_at"] == "extract" and out["final"] is None
    assert len(c.calls) == 1


def test_gate_is_called_after_every_step_with_name_and_output():
    seen = []
    c = ScriptClient(["a", "b", "c"])
    p.prompt_chain(c, "x", STEPS, model="m", gate=lambda s, o: seen.append((s, o)) or True)
    assert seen == [("extract", "a"), ("draft", "b"), ("check", "c")]


def test_empty_chain_makes_no_calls():
    c = ScriptClient([])
    out = p.prompt_chain(c, "x", [], model="m")
    assert out["final"] == "x" and not c.calls
