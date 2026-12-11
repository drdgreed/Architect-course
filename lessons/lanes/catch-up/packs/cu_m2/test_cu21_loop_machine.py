"""CU-2.1 acceptance tests: a bounded loop and a state machine. No model, no network."""
import pytest

from loop_machine import IllegalTransition, Machine, run_loop


def scripted(*acts):
    """A decide() that plays back a fixed list of actions, one per turn."""
    it = iter(acts)
    return lambda history: next(it)


def tool(name, **args):
    return {"action": "tool", "name": name, "args": args, "tokens": 10}


def final(text):
    return {"action": "final", "text": text, "tokens": 10}


TOOLS = {"double": lambda n: n * 2, "boom": lambda: (_ for _ in ()).throw(RuntimeError("down"))}


def test_a_final_answer_stops_the_loop_after_its_turn():
    r = run_loop(scripted(tool("double", n=2), final("4")), TOOLS)
    assert (r["stop"], r["answer"], r["turns"]) == ("final", "4", 2)
    assert r["history"][0]["result"] == 4 and r["history"][0]["ok"] is True


def test_the_turn_cap_ends_a_loop_that_never_finishes():
    r = run_loop(lambda h: tool("double", n=len(h)), TOOLS, max_turns=3)
    assert (r["stop"], r["turns"], r["answer"]) == ("max_turns", 3, None)
    assert len(r["history"]) == 3


def test_the_token_budget_stops_the_loop_before_the_over_budget_action_runs():
    r = run_loop(lambda h: tool("double", n=len(h)), TOOLS, max_turns=50, token_budget=25)
    assert r["stop"] == "token_budget"
    assert r["tokens"] == 30
    assert len(r["history"]) == 2  # the third action pushed the total over 25 and was not run


def test_a_tool_error_goes_into_the_history_and_the_loop_continues():
    r = run_loop(scripted(tool("boom"), final("recovered")), TOOLS)
    assert r["stop"] == "final"
    assert r["history"][0]["ok"] is False and "down" in r["history"][0]["error"]


def test_an_unknown_tool_is_an_error_entry_not_a_crash():
    r = run_loop(scripted(tool("nope"), final("ok")), TOOLS)
    assert r["history"][0]["ok"] is False and "unknown tool" in r["history"][0]["error"]


def test_the_same_failing_call_twice_in_a_row_stops_the_loop():
    r = run_loop(scripted(tool("boom"), tool("boom"), final("never reached")), TOOLS)
    assert (r["stop"], r["turns"]) == ("repeat_failure", 2)


def test_a_success_between_failures_resets_the_repeat_rule():
    r = run_loop(scripted(tool("boom"), tool("double", n=1), tool("boom"), final("done")), TOOLS)
    assert r["stop"] == "final"


def test_a_different_failure_does_not_count_as_a_repeat():
    r = run_loop(scripted(tool("boom"), tool("nope"), tool("boom"), final("done")), TOOLS)
    assert r["stop"] == "final"


def test_a_malformed_action_stops_the_loop():
    r = run_loop(scripted({"action": "dance"}), TOOLS)
    assert r["stop"] == "bad_action"


def test_the_history_given_to_decide_is_a_copy():
    seen = []

    def decide(history):
        history.append("tampered")
        seen.append(len(history))
        return final("x") if len(seen) > 1 else tool("double", n=1)

    r = run_loop(decide, TOOLS)
    assert r["stop"] == "final" and all(isinstance(h, dict) for h in r["history"])


# ---- the state machine

TABLE = {
    ("thinking", "call_tool"): "acting",
    ("acting", "tool_result"): "thinking",
    ("thinking", "answer"): "done",
    ("thinking", "cap_hit"): "stopped",
}


def machine():
    return Machine(TABLE, "thinking", terminal=("done", "stopped"))


def test_a_legal_event_moves_the_machine_and_is_recorded():
    m = machine()
    assert m.fire("call_tool") == "acting" and m.state == "acting"
    assert m.history == [("thinking", "call_tool", "acting")]


def test_an_event_that_is_not_in_the_table_raises():
    m = machine()
    with pytest.raises(IllegalTransition):
        m.fire("tool_result")
    assert m.state == "thinking"  # a refused event changes nothing


def test_available_lists_the_events_the_current_state_accepts():
    m = machine()
    assert m.available() == ["answer", "call_tool", "cap_hit"]
    m.fire("call_tool")
    assert m.available() == ["tool_result"]


def test_a_finished_machine_accepts_nothing():
    m = machine()
    m.fire("answer")
    assert m.is_done and m.available() == []
    with pytest.raises(IllegalTransition):
        m.fire("call_tool")


def test_the_machine_copies_the_table():
    t = dict(TABLE)
    m = Machine(t, "thinking", terminal=("done",))
    t.clear()
    assert m.fire("call_tool") == "acting"


def test_spending_exactly_the_budget_is_allowed():
    r = run_loop(lambda h: tool("double", n=len(h)), TOOLS, max_turns=3, token_budget=30)
    assert r["stop"] == "max_turns" and r["tokens"] == 30


# R2-lanes-a-17: an unhashable tool name, negative tokens and bad limits.
def test_an_unhashable_tool_name_stops_the_loop_cleanly():
    out = run_loop(scripted({"action": "tool", "name": ["x"], "args": {}, "tokens": 1}), {})
    assert out["stop"] == "bad_action"


@pytest.mark.parametrize("tokens", [-1000, float("nan"), "5", True])
def test_a_bad_token_count_cannot_lower_the_total_or_defeat_the_budget(tokens):
    out = run_loop(scripted({"action": "tool", "name": "t", "args": {}, "tokens": tokens}), {"t": lambda: 1},
                   token_budget=10)
    assert out["stop"] == "bad_action"


@pytest.mark.parametrize("kw", [{"max_turns": 0}, {"max_turns": True}, {"token_budget": float("nan")},
                                {"token_budget": -1}, {"token_budget": "9"}])
def test_bad_limits_are_refused(kw):
    with pytest.raises(ValueError):
        run_loop(scripted({"action": "final", "text": "x"}), {}, **kw)
