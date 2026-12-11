"""CU-2.4 acceptance tests: a toy MCP-shaped server, client and host."""
import pytest

from toy_mcp import ToyClient, ToyError, ToyHost, ToyServer

SCHEMA = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}


def kb_server():
    s = ToyServer("kb")
    s.tool("search_policy", "Search the refund policy text for a word.", SCHEMA,
           lambda a: "30-day window" if a["query"] == "refund" else "no match")
    s.tool("explode", "Always fails, to show an error result.", SCHEMA, lambda a: 1 / 0)
    s.resource("coc://policies/current", "Refunds within 30 days. Over 50 USD needs approval.")
    return s


def rpc(method, mid=1, **params):
    m = {"jsonrpc": "2.0", "id": mid, "method": method}
    if params:
        m["params"] = params
    return m


def test_initialize_names_the_server_and_its_capabilities():
    r = kb_server().handle(rpc("initialize"))["result"]
    assert r["serverInfo"]["name"] == "kb" and "tools" in r["capabilities"]


def test_tools_list_returns_name_description_and_schema_sorted():
    tools = kb_server().handle(rpc("tools/list"))["result"]["tools"]
    assert [t["name"] for t in tools] == ["explode", "search_policy"]
    assert tools[1]["inputSchema"] == SCHEMA and "refund" in tools[1]["description"]


def test_tools_call_wraps_the_text_in_a_content_block():
    r = kb_server().handle(rpc("tools/call", name="search_policy", arguments={"query": "refund"}))["result"]
    assert r == {"content": [{"type": "text", "text": "30-day window"}], "isError": False}


def test_a_failing_tool_is_an_error_result_not_a_protocol_error():
    r = kb_server().handle(rpc("tools/call", name="explode", arguments={"query": "x"}))
    assert "error" not in r and r["result"]["isError"] is True
    assert "division" in r["result"]["content"][0]["text"]


def test_an_unknown_tool_is_a_protocol_error_32602():
    r = kb_server().handle(rpc("tools/call", name="nope"))
    assert r["error"]["code"] == -32602 and r["id"] == 1


def test_an_unknown_method_is_32601_and_a_non_jsonrpc_message_is_32600():
    s = kb_server()
    assert s.handle(rpc("prompts/list"))["error"]["code"] == -32601
    assert s.handle({"id": 7, "method": "tools/list"})["error"]["code"] == -32600
    assert s.handle("hello")["error"]["code"] == -32600


def test_a_message_without_an_id_is_a_notification_and_gets_no_reply():
    assert kb_server().handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_resources_are_listed_and_read_by_uri():
    s = kb_server()
    listed = s.handle(rpc("resources/list"))["result"]["resources"]
    assert listed == [{"uri": "coc://policies/current", "name": "current"}]
    got = s.handle(rpc("resources/read", uri="coc://policies/current"))["result"]["contents"][0]
    assert got["uri"] == "coc://policies/current" and "30 days" in got["text"]
    assert s.handle(rpc("resources/read", uri="coc://nope"))["error"]["code"] == -32602


def test_the_reply_carries_the_request_id():
    assert kb_server().handle(rpc("tools/list", mid=41))["id"] == 41


def test_the_client_numbers_requests_and_raises_on_protocol_errors():
    c = ToyClient(kb_server())
    assert c.list_tools() == ["explode", "search_policy"]
    with pytest.raises(ToyError) as e:
        c.call_tool("nope", {})
    assert e.value.code == -32602
    assert c.call_tool("search_policy", {"query": "refund"}) == {"is_error": False, "text": "30-day window"}
    assert c.call_tool("explode", {"query": "x"})["is_error"] is True
    assert "30 days" in c.read_resource("coc://policies/current")


def test_the_host_prefixes_tool_names_with_the_server_name_and_routes_calls():
    h = ToyHost()
    h.add_server(kb_server())
    other = ToyServer("tickets")
    other.tool("open_ticket", "Open a ticket for a customer.", SCHEMA, lambda a: "T-1")
    h.add_server(other)
    assert h.tools() == ["mcp__kb__explode", "mcp__kb__search_policy", "mcp__tickets__open_ticket"]
    assert h.call("mcp__tickets__open_ticket", {"query": "x"}) == {"is_error": False, "text": "T-1"}
    assert h.call("mcp__kb__search_policy", {"query": "refund"})["text"] == "30-day window"


def test_the_host_refuses_names_it_does_not_own():
    h = ToyHost()
    h.add_server(kb_server())
    for bad in ("search_policy", "mcp__other__search_policy", "kb__search_policy"):
        with pytest.raises(KeyError):
            h.call(bad, {})


# R-LA-26
def test_non_object_params_get_an_error_reply_not_a_crash():
    srv = ToyServer("s")
    reply = srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": ["x"]})
    assert reply["error"]["code"] == -32602


def test_host_refuses_a_duplicate_server_name_and_a_name_with_double_underscore():
    host = ToyHost()
    host.add_server(ToyServer("a"))
    with pytest.raises(ValueError):
        host.add_server(ToyServer("a"))
    with pytest.raises(ValueError):
        host.add_server(ToyServer("a__b"))


# R2-lanes-a-15: an unhashable name or uri is a -32602 reply, not a crash.
@pytest.mark.parametrize("params", [{"name": ["x"]}, {"name": {"a": 1}}, {"name": "search", "arguments": [1]}])
def test_a_bad_tool_name_or_arguments_get_32602(params):
    reply = kb_server().handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params})
    assert reply["error"]["code"] == -32602


def test_a_list_as_a_resource_uri_gets_32602():
    reply = kb_server().handle({"jsonrpc": "2.0", "id": 1, "method": "resources/read", "params": {"uri": ["a"]}})
    assert reply["error"]["code"] == -32602
