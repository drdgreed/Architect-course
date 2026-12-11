"""Lab 1 acceptance tests: the Messages API tool-use loop.

Contract (put it in coc_tools/loop.py):

    run_agent(client, *, model, system, tools, registry, user_message,
              max_turns=8, max_tool_errors=3, tool_choice=None) -> AgentResult

AgentResult has .text (str), .turns (int) and .stop (str).
Each registry entry maps a tool name to a function that takes the tool input as
keyword arguments and returns a string.
Source for the rules tested here:
https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls
"""
from coc_tools.loop import run_agent

TOOLS = [{"name": "echo", "description": "x", "input_schema": {"type": "object", "properties": {}}}]


def run(client, registry, **kw):
    return run_agent(client, model="claude-sonnet-5-5", system="s", tools=TOOLS,
                     registry=registry, user_message="hi", **kw)


def tool_result_message(call):
    """The last message of a request, which must be the user turn with results."""
    last = call["messages"][-1]
    assert last["role"] == "user"
    return last["content"]


def test_plain_answer_needs_one_call(make_client, blocks):
    client = make_client([blocks.reply("end_turn", blocks.text("Hello."))])
    result = run(client, {})
    assert result.text == "Hello."
    assert result.stop == "end_turn"
    assert result.turns == 1
    assert len(client.calls) == 1


def test_request_carries_model_system_tools_and_no_tool_choice_by_default(make_client, blocks):
    client = make_client([blocks.reply("end_turn", blocks.text("ok"))])
    run(client, {})
    call = client.calls[0]
    assert call["model"] == "claude-sonnet-5-5"
    assert call["system"] == "s"
    assert call["tools"] == TOOLS
    assert call["max_tokens"] > 0
    assert "tool_choice" not in call


def test_tool_result_goes_back_in_one_user_message_with_matching_id(make_client, blocks):
    client = make_client([
        blocks.reply("tool_use", blocks.text("Checking."), blocks.tool_use("toolu_1", "echo", {"v": "a"})),
        blocks.reply("end_turn", blocks.text("Done.")),
    ])
    result = run(client, {"echo": lambda v: "got " + v})
    assert result.text == "Done."
    assert result.turns == 2
    content = tool_result_message(client.calls[1])
    assert content[0]["type"] == "tool_result"          # results come first
    assert content[0]["tool_use_id"] == "toolu_1"
    assert content[0]["content"] == "got a"
    assert not content[0].get("is_error")


def test_assistant_turn_is_replayed_unchanged_before_the_results(make_client, blocks):
    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("toolu_1", "echo", {"v": "a"})),
        blocks.reply("end_turn", blocks.text("Done.")),
    ])
    run(client, {"echo": lambda v: v})
    messages = client.calls[1]["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant", "user"]
    assistant_blocks = messages[1]["content"]
    assert any(getattr(b, "type", None) == "tool_use" or (isinstance(b, dict) and b.get("type") == "tool_use")
               for b in assistant_blocks)


def test_parallel_calls_return_every_result_in_a_single_user_message(make_client, blocks):
    client = make_client([
        blocks.reply("tool_use",
                     blocks.tool_use("toolu_a", "echo", {"v": "1"}),
                     blocks.tool_use("toolu_b", "echo", {"v": "2"})),
        blocks.reply("end_turn", blocks.text("Both done.")),
    ])
    run(client, {"echo": lambda v: "r" + v})
    content = tool_result_message(client.calls[1])
    assert [c["tool_use_id"] for c in content] == ["toolu_a", "toolu_b"]
    assert [c["content"] for c in content] == ["r1", "r2"]
    assert len(client.calls) == 2


def test_failing_tool_becomes_an_error_result_not_a_crash(make_client, blocks):
    def boom(v):
        raise RuntimeError("database offline")

    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("toolu_1", "echo", {"v": "a"})),
        blocks.reply("end_turn", blocks.text("Sorry, the lookup failed.")),
    ])
    result = run(client, {"echo": boom})
    assert result.stop == "end_turn"
    item = tool_result_message(client.calls[1])[0]
    assert item["is_error"] is True
    # R-M01-13: replaced the old assertion that "database offline" reached the model. The exception text of an
    # unexpected failure can hold a path or a connection string, so the model gets a fixed sentence instead.
    assert "database offline" not in item["content"]
    assert "failed unexpectedly" in item["content"]


def test_unknown_tool_is_an_error_result_that_names_the_valid_tools(make_client, blocks):
    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("toolu_1", "nope", {})),
        blocks.reply("end_turn", blocks.text("ok")),
    ])
    run(client, {"echo": lambda: "x"})
    item = tool_result_message(client.calls[1])[0]
    assert item["is_error"] is True
    assert "nope" in item["content"] and "echo" in item["content"]


def test_bad_arguments_are_an_error_result(make_client, blocks):
    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("toolu_1", "echo", {"wrong": 1})),
        blocks.reply("end_turn", blocks.text("ok")),
    ])
    run(client, {"echo": lambda v: v})
    assert tool_result_message(client.calls[1])[0]["is_error"] is True


def test_turn_cap_stops_a_runaway_loop(make_client, blocks):
    script = [blocks.reply("tool_use", blocks.tool_use("t%d" % i, "echo", {"v": "a"})) for i in range(10)]
    client = make_client(script)
    result = run(client, {"echo": lambda v: v}, max_turns=3)
    assert result.stop == "max_turns"
    assert len(client.calls) == 3


def test_repeated_errors_hit_the_retry_cap(make_client, blocks):
    def always_fail(v):
        raise RuntimeError("still down")

    script = [blocks.reply("tool_use", blocks.tool_use("t%d" % i, "echo", {"v": "a"})) for i in range(10)]
    client = make_client(script)
    result = run(client, {"echo": always_fail}, max_turns=10, max_tool_errors=2)
    assert result.stop == "error_cap"
    assert len(client.calls) == 2


def test_a_success_resets_the_error_count(make_client, blocks):
    state = {"n": 0}

    def flaky(v):
        state["n"] += 1
        if state["n"] in (1, 3):
            raise RuntimeError("blip")
        return "ok"

    script = [blocks.reply("tool_use", blocks.tool_use("t%d" % i, "echo", {"v": "a"})) for i in range(3)]
    script.append(blocks.reply("end_turn", blocks.text("fine")))
    client = make_client(script)
    result = run(client, {"echo": flaky}, max_turns=6, max_tool_errors=2)
    assert result.stop == "end_turn"


def test_non_tool_stop_reasons_end_the_loop_and_are_reported(make_client, blocks):
    client = make_client([blocks.reply("max_tokens", blocks.text("partial"))])
    result = run(client, {})
    assert result.stop == "max_tokens"
    assert result.text == "partial"


def test_tool_error_text_reaches_the_model_unchanged(make_client, blocks):
    from coc_tools.domain import ToolError

    def refuse(v):
        raise ToolError("Order 'x' not found. Order IDs look like ORD-10001.")

    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("toolu_1", "echo", {"v": "a"})),
        blocks.reply("end_turn", blocks.text("ok")),
    ])
    run(client, {"echo": refuse})
    assert "Order IDs look like ORD-10001" in tool_result_message(client.calls[1])[0]["content"]


def test_secret_in_an_unexpected_exception_never_reaches_the_model(make_client, blocks):
    def boom(v):
        raise RuntimeError("conn string postgres://user:pw@db/x failed")

    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("toolu_1", "echo", {"v": "a"})),
        blocks.reply("end_turn", blocks.text("ok")),
    ])
    run(client, {"echo": boom})
    assert "pw@db" not in tool_result_message(client.calls[1])[0]["content"]


def test_a_type_error_inside_a_correctly_called_tool_is_not_reported_as_bad_arguments(make_client, blocks):
    def buggy(v):
        return 1 + "a"  # our bug, not the model's mistake

    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("toolu_1", "echo", {"v": "a"})),
        blocks.reply("end_turn", blocks.text("ok")),
    ])
    run(client, {"echo": buggy})
    content = tool_result_message(client.calls[1])[0]["content"]
    assert "Bad arguments" not in content and "input_schema" not in content


def test_tool_use_stop_with_no_tool_use_block_stops_as_malformed(make_client, blocks):
    client = make_client([blocks.reply("tool_use", blocks.text("thinking out loud"))])
    result = run(client, {"echo": lambda: "x"})
    assert result.stop == "malformed" and len(client.calls) == 1


def test_a_non_object_input_on_a_write_tool_is_an_error_and_is_never_sent_for_approval(make_client, blocks):  # R2-lessons-m0-m1-08
    from coc_tools import flights
    asked = []
    client = make_client([blocks.reply("tool_use", blocks.tool_use("t1", "flights_book", ["x"])),
                          blocks.reply("end_turn", blocks.text("ok"))])
    result = run_agent(client, model="claude-sonnet-5-5", system="s", tools=flights.TOOLS,
                       registry=flights.build_registry(flights.Flights()), user_message="book",
                       approve=lambda n, a: asked.append(n) or True)
    assert asked == [] and result.tool_calls[0][2] is True
