"""Lab 1 acceptance tests: stop_reason-driven loop on the raw Messages API.

Learners run these; they do not write them. Run from your lab directory:
    LAB_DIR=. pytest -q --tb=short path/to/lessons/m2_1/test_lab1_react_loop.py
"""
import ast
import os

import pytest

from fakes import FakeClient, reply, text, tool_use

agent_loop = pytest.importorskip("agent_loop", reason="agent_loop.py not found in LAB_DIR")
run_agent = agent_loop.run_agent

DEFS = [{"name": "lookup_order", "description": "Look up an order by id.",
         "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}},
                          "required": ["order_id"]}}]


def lookup_order(order_id):
    if order_id == "ORD-001":
        return '{"id": "ORD-001", "status": "shipped"}'
    raise KeyError(f"order {order_id} not found")


FNS = {"lookup_order": lookup_order}


def run(script, **kw):
    client = FakeClient(script)
    res = run_agent(client, "Where is ORD-001?", FNS, DEFS, model="test-model", **kw)
    return client, res


def test_plain_answer_ends_on_end_turn():
    client, res = run([reply(text("Hello."))])
    assert res.answer == "Hello." and res.stop == "end_turn" and res.turns == 1
    assert len(client.calls) == 1


def test_tool_round_trip_follows_the_api_contract():
    client, res = run([reply(text("Checking."), tool_use("t1", "lookup_order", order_id="ORD-001")),
                       reply(text("It shipped."))])
    assert res.answer == "It shipped." and res.turns == 2
    second = client.calls[1]["messages"]
    assert second[-2]["role"] == "assistant"
    last = second[-1]
    assert last["role"] == "user"
    first_block = last["content"][0]
    assert first_block["type"] == "tool_result" and first_block["tool_use_id"] == "t1"
    assert "shipped" in first_block["content"]
    assert client.calls[1]["tools"] == DEFS  # same tools on every request


def test_parallel_tool_calls_get_one_result_each_in_one_user_message():
    two = reply(tool_use("a", "lookup_order", order_id="ORD-001"),
                tool_use("b", "lookup_order", order_id="ORD-001"))
    client, res = run([two, reply(text("done"))])
    blocks = client.calls[1]["messages"][-1]["content"]
    assert [b["tool_use_id"] for b in blocks] == ["a", "b"]
    assert all(b["type"] == "tool_result" for b in blocks)


def test_tool_exception_becomes_is_error_result_not_a_crash():
    client, res = run([reply(tool_use("t1", "lookup_order", order_id="ORD-999")),
                       reply(text("No such order."))])
    block = client.calls[1]["messages"][-1]["content"][0]
    assert block["is_error"] is True and "ORD-999" in block["content"]
    assert res.stop == "end_turn"


def test_unknown_tool_is_reported_to_the_model():
    client, res = run([reply(tool_use("t1", "delete_everything")), reply(text("Sorry."))])
    block = client.calls[1]["messages"][-1]["content"][0]
    assert block["is_error"] is True and "delete_everything" in block["content"]


def test_turn_cap_stops_a_runaway_loop():
    script = [reply(tool_use(f"t{i}", "lookup_order", order_id="ORD-001")) for i in range(50)]
    client, res = run(script, max_turns=4)
    assert res.stop == "max_turns" and res.turns == 4 and len(client.calls) == 4


def test_repeated_identical_failure_stops_early():
    script = [reply(tool_use(f"t{i}", "lookup_order", order_id="ORD-999")) for i in range(10)]
    client, res = run(script, max_turns=10)
    assert res.stop == "repeat_failure"
    assert res.turns == 2 and len(client.calls) == 2


def test_different_failures_do_not_trip_the_repeat_rule():
    script = [reply(tool_use("t1", "lookup_order", order_id="ORD-998")),
              reply(tool_use("t2", "lookup_order", order_id="ORD-999")),
              reply(text("Neither exists."))]
    client, res = run(script)
    assert res.stop == "end_turn" and res.turns == 3


def test_token_budget_stops_the_loop():
    script = [reply(tool_use(f"t{i}", "lookup_order", order_id="ORD-001"), in_tok=900, out_tok=100)
              for i in range(10)]
    client, res = run(script, token_budget=2500)
    assert res.stop == "token_budget" and res.turns == 3
    assert res.input_tokens == 2700 and res.output_tokens == 300


def test_max_tokens_and_refusal_are_reported_not_raised():
    _, res = run([reply(text("Partial"), stop_reason="max_tokens")])
    assert res.stop == "max_tokens" and res.answer == "Partial"
    _, res = run([reply(text("I can't help with that."), stop_reason="refusal")])
    assert res.stop == "refusal"


def test_no_sdk_managed_loop_is_used():
    """MP-3 rule: the loop is yours. No tool runner, no Agent SDK, no framework."""
    path = os.path.join(os.path.dirname(agent_loop.__file__), "agent_loop.py")
    tree = ast.parse(open(path).read())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & {"claude_agent_sdk", "langgraph", "langchain", "litellm", "openai"}
    assert "tool_runner" not in open(path).read()
