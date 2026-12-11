"""R4: PP-1 retrieval behind a framework-independent MCP server, and a client that calls it."""
import io
import json

import pytest


@pytest.fixture
def kb(policies_dir):
    from app.kb import KnowledgeBase

    return KnowledgeBase(policies_dir)


@pytest.fixture
def server(kb):
    from app.kb_server import build_kb_server

    return build_kb_server(kb)


@pytest.fixture
def client(server):
    from app.mcp import InProcessTransport, McpClient

    c = McpClient(InProcessTransport(server))
    c.initialize()
    return c


# ---- knowledge base -------------------------------------------------------------------------
def test_search_ranks_the_matching_document_first_and_returns_source_and_section(kb):
    top = kb.search("How many days to request a refund after delivery?", k=3)[0]
    assert top["source"] == "refund-policy.md" and top["section"] and top["text"] and 0 < top["score"] <= 1.0
    assert kb.search("how long does standard shipping take with the carrier")[0]["source"] == "shipping-policy.md"
    assert kb.search("warranty months for manufacturing defects")[0]["source"] == "warranty-policy.md"


def test_search_returns_nothing_when_no_passage_shares_a_term_with_the_query(kb):
    assert kb.search("quantum chromodynamics lattice") == []
    assert kb.search("   ") == []


def test_k_limits_the_number_of_passages(kb):
    assert len(kb.search("refund shipping warranty", k=2)) <= 2


# ---- server ---------------------------------------------------------------------------------
def test_initialize_reports_server_info_and_tools_capability(server):
    r = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert r["id"] == 1 and r["result"]["serverInfo"]["name"] and "tools" in r["result"]["capabilities"]


def test_the_server_exposes_search_only_and_no_write_tools(server):
    r = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = r["result"]["tools"]
    assert [t["name"] for t in tools] == ["search_policy"]
    t = tools[0]
    assert t["description"] and t["inputSchema"]["required"] == ["query"]


def test_tools_call_returns_text_content_holding_json_passages(server):
    r = server.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                       "params": {"name": "search_policy", "arguments": {"query": "refund window", "k": 2}}})
    assert r["result"]["isError"] is False
    block = r["result"]["content"][0]
    assert block["type"] == "text"
    assert json.loads(block["text"])[0]["source"] == "refund-policy.md"


@pytest.mark.parametrize("args", [{}, {"query": ""}, {"query": 5}, {"query": "refund", "k": 0},
                                  {"query": "refund", "k": 99}, {"query": "refund", "k": "3"}])
def test_bad_tool_arguments_are_a_tool_error_the_model_can_read_not_a_protocol_error(server, args):
    r = server.handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                       "params": {"name": "search_policy", "arguments": args}})
    assert "error" not in r and r["result"]["isError"] is True and r["result"]["content"][0]["text"]


def test_unknown_tool_and_unknown_method_are_protocol_errors(server):
    unknown_tool = server.handle({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "issue_refund"}})
    assert unknown_tool["error"]["code"] == -32602
    assert server.handle({"jsonrpc": "2.0", "id": 6, "method": "resources/list"})["error"]["code"] == -32601


def test_notifications_get_no_reply_and_malformed_input_gets_an_error(server):
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert json.loads(server.handle_line("{not json"))["error"]["code"] == -32700
    assert server.handle({"id": 1, "method": "ping"})["error"]["code"] == -32600  # missing jsonrpc


def test_stdio_loop_answers_one_line_per_request_and_stays_silent_for_notifications(server):
    from app.mcp import serve_stdio

    lines = [json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}),
             json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
             json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})]
    out = io.StringIO()
    serve_stdio(server, io.StringIO("\n".join(lines) + "\n"), out)
    replies = [json.loads(x) for x in out.getvalue().splitlines()]
    assert [r["id"] for r in replies] == [1, 2]


def test_the_generic_server_can_host_any_handler():
    from app.mcp import McpServer

    s = McpServer("t")
    s.tool("echo", "Echo text.", {"type": "object", "properties": {"t": {"type": "string"}}, "required": ["t"]},
           lambda a: a["t"].upper())
    r = s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "echo", "arguments": {"t": "hi"}}})
    assert r["result"]["content"][0]["text"] == "HI"


# ---- client ---------------------------------------------------------------------------------
def test_client_lists_tools_and_calls_a_tool(client):
    assert [t["name"] for t in client.list_tools()] == ["search_policy"]
    hits = json.loads(client.call_tool("search_policy", {"query": "express shipping days"}))
    assert hits[0]["source"] == "shipping-policy.md"


def test_client_raises_a_tool_error_for_is_error_results_and_a_protocol_error_otherwise(client):
    from app.mcp import McpError, McpToolError

    with pytest.raises(McpToolError):
        client.call_tool("search_policy", {"query": ""})
    with pytest.raises(McpError) as e:
        client.call_tool("no_such_tool", {})
    assert e.value.code == -32602


def test_every_message_the_client_sends_is_plain_json(server):
    from app.mcp import McpClient

    sent = []

    class Spy:
        def send(self, message):
            sent.append(json.loads(json.dumps(message)))
            return server.handle(sent[-1])

    c = McpClient(Spy())
    c.initialize()
    c.list_tools()
    assert [m["method"] for m in sent] == ["initialize", "notifications/initialized", "tools/list"]
    assert all(m["jsonrpc"] == "2.0" for m in sent) and len({m.get("id") for m in sent if "id" in m}) == 2
