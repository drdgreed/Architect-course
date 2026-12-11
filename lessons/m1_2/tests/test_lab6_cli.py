"""Lab 6 acceptance tests: the MP-2 CLI agent and the approval gate (mLO-1.2c).

Contract:
  coc_tools/loop.py: run_agent(..., requires_approval=frozenset(), approve=None). Before running a tool whose name is in
    requires_approval, the loop calls approve(tool_name, tool_input) -> bool. If it returns False, or approve is None,
    the tool does NOT run and the model gets a tool_result with is_error true and the text "Not approved by the user".
    AgentResult gains .tool_calls: a list of (name, input, is_error) in call order.
  coc_tools/cli.py: run_cli(client, message, *, approve, model="claude-sonnet-5-5", max_turns=8) -> AgentResult
    runs the loop with TOOLS from definitions.py and a registry over domain.py, with refunds_issue in requires_approval.
    main(argv) -> int parses one positional customer message; it returns 2 and runs nothing when ANTHROPIC_API_KEY is unset.
The approval is made in code outside the model: the model cannot satisfy it by filling in an argument.
"""
import json

import pytest

from coc_tools import cli, domain
from coc_tools.loop import run_agent

TOOLS = [{"name": "echo", "description": "x", "input_schema": {"type": "object", "properties": {}}}]


@pytest.fixture(autouse=True)
def clean():
    domain.reset()


def refund_script(blocks, confirmed_arg=True):
    return [
        blocks.reply("tool_use", blocks.tool_use("t1", "orders_get", {"order_id": "ORD-10001"})),
        blocks.reply("tool_use", blocks.tool_use("t2", "refunds_check",
                                                 {"order_id": "ORD-10001", "reason": "arrived broken"})),
        blocks.reply("tool_use", blocks.tool_use("t3", "refunds_issue",
                                                 {"order_id": "ORD-10001", "amount_usd": 49.99,
                                                  "idempotency_key": "k1", "confirmed": confirmed_arg})),
        blocks.reply("end_turn", blocks.text("Done.")),
    ]


def test_agent_runs_read_tools_in_order_then_stops_before_the_write_when_denied(make_client, blocks):
    client = make_client(refund_script(blocks))
    result = cli.run_cli(client, "ORD-10001 arrived broken, refund it", approve=lambda n, i: False)
    assert [c[0] for c in result.tool_calls] == ["orders_get", "refunds_check", "refunds_issue"]
    assert result.tool_calls[2][2] is True          # the write came back as an error
    assert domain.LEDGER == {}                       # nothing was written


def test_model_setting_confirmed_true_cannot_defeat_the_gate(make_client, blocks):
    client = make_client(refund_script(blocks, confirmed_arg=True))
    cli.run_cli(client, "refund ORD-10001", approve=lambda n, i: False)
    last = client.calls[3]["messages"][-1]["content"][0]
    assert last["is_error"] is True
    assert "Not approved by the user" in last["content"]
    assert domain.LEDGER == {}


def test_write_runs_when_the_human_approves(make_client, blocks):
    seen = []

    def approve(name, tool_input):
        seen.append((name, tool_input["order_id"]))
        return True

    client = make_client(refund_script(blocks))
    result = cli.run_cli(client, "refund ORD-10001", approve=approve)
    assert seen == [("refunds_issue", "ORD-10001")]  # reads are never sent to the approver
    assert result.tool_calls[2][2] is False
    assert len(domain.LEDGER) == 1


def test_no_callback_fails_closed(make_client, blocks):
    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("t1", "echo", {})),
        blocks.reply("end_turn", blocks.text("ok")),
    ])
    ran = []
    run_agent(client, model="claude-sonnet-5-5", system="s", tools=TOOLS,
              registry={"echo": lambda: ran.append(1) or "x"}, user_message="hi",
              requires_approval=frozenset({"echo"}))
    assert ran == []


def test_tools_not_flagged_never_call_the_approver(make_client, blocks):
    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("t1", "echo", {})),
        blocks.reply("end_turn", blocks.text("ok")),
    ])
    asked = []
    result = run_agent(client, model="claude-sonnet-5-5", system="s", tools=TOOLS,
                       registry={"echo": lambda: "x"}, user_message="hi",
                       requires_approval=frozenset({"other"}),
                       approve=lambda n, i: asked.append(n) or False)
    assert asked == [] and result.tool_calls == [("echo", {}, False)]


def test_the_registry_covers_every_tool_definition():
    names = {t["name"] for t in cli.TOOLS}
    assert names == set(cli.build_registry())
    assert "refunds_issue" in cli.REQUIRES_APPROVAL
    assert not set(cli.READ_ONLY) & cli.REQUIRES_APPROVAL


def test_main_without_a_key_runs_nothing_and_returns_2(monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert cli.main(["refund ORD-10001"]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_tool_results_are_json_the_model_can_read(make_client, blocks):
    client = make_client(refund_script(blocks))
    cli.run_cli(client, "refund ORD-10001", approve=lambda n, i: True)
    first = client.calls[1]["messages"][-1]["content"][0]["content"]
    assert json.loads(first)["status"] == "DELIVERED"


def test_ask_human_treats_a_closed_stdin_as_a_no(monkeypatch):
    def eof(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    assert cli.ask_human("refunds_issue", {}) is False


@pytest.mark.parametrize("stop", ["error_cap", "max_turns", "malformed", "max_tokens", "refusal", "pause_turn",
                                  "model_context_window_exceeded"])  # R2-lessons-m0-m1-03
def test_main_exits_non_zero_when_the_agent_did_not_finish(monkeypatch, capsys, stop):
    import sys
    import types
    from coc_tools.loop import AgentResult
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(Anthropic=lambda: object()))
    monkeypatch.setattr(cli, "run_cli", lambda *a, **k: AgentResult("half", 3, stop, []))
    assert cli.main(["hi"]) == 1
    assert "stopped early" in capsys.readouterr().err


def test_a_write_tool_missing_from_requires_approval_is_still_guarded(make_client, blocks):
    # R-M01-11: the mark on the function is the guard; the caller's list is only an addition to it.
    client = make_client(refund_script(blocks))
    result = run_agent(client, model="claude-sonnet-5-5", system="s", tools=cli.TOOLS, registry=cli.build_registry(),
                       user_message="refund")  # no requires_approval, no approve
    assert result.tool_calls[2][2] is True and domain.LEDGER == {}


@pytest.mark.parametrize("stop", ["end_turn", "stop_sequence"])
def test_main_exits_zero_on_a_finished_answer(monkeypatch, stop):
    import sys
    import types
    from coc_tools.loop import AgentResult
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(Anthropic=lambda: object()))
    monkeypatch.setattr(cli, "run_cli", lambda *a, **k: AgentResult("done", 1, stop, []))
    assert cli.main(["hi"]) == 0
