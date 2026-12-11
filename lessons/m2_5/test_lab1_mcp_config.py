# lessons/m2_5/test_lab1_mcp_config.py: learners run these, they do not write them.
# Copy with mcp_config_lint.py next to your project's .mcp.json, then:  pytest -q --tb=short
import json
import os

import pytest

from mcp_config_lint import lint_mcp_json

MCP_JSON = os.environ.get("MCP_JSON", ".mcp.json")


def _cfg(server):
    return json.dumps({"mcpServers": {"s": server}})


# --- the checker -------------------------------------------------------------------

def test_accepts_http_with_expansion():
    cfg = _cfg({"type": "http", "url": "${COC_URL:-https://tickets.example.com}/mcp",
                "headers": {"Authorization": "Bearer ${COC_TOKEN}"}})
    assert lint_mcp_json(cfg) == []


def test_rejects_sse():
    assert any("deprecated" in p for p in lint_mcp_json(_cfg({"type": "sse", "url": "https://x.example/sse"})))


def test_rejects_literal_secret():
    cfg = _cfg({"type": "http", "url": "https://x.example/mcp",
                "headers": {"Authorization": "Bearer abcdefghijklmnop12345"}})
    assert any("literal secret" in p for p in lint_mcp_json(cfg))


def test_flags_credential_variable_names_that_read_as_empty():
    cfg = _cfg({"type": "http", "url": "https://x.example/mcp",
                "headers": {"Authorization": "Bearer ${ANTHROPIC_API_KEY}"}})
    assert any("read as empty" in p for p in lint_mcp_json(cfg))


def test_rejects_plain_http_to_a_remote_host():
    assert any("https" in p for p in lint_mcp_json(_cfg({"type": "http", "url": "http://x.example/mcp"})))


def test_requires_command_for_stdio():
    assert any("command" in p for p in lint_mcp_json(_cfg({"type": "stdio"})))


# --- the learner's artifact --------------------------------------------------------

@pytest.fixture(scope="module")
def mine():
    if not os.path.exists(MCP_JSON):
        pytest.fail("no .mcp.json at %s" % MCP_JSON)
    return open(MCP_JSON, encoding="utf-8").read()


def test_my_config_passes_the_checker(mine):
    assert lint_mcp_json(mine) == []


def test_my_config_has_a_local_stdio_and_a_remote_http_server(mine):
    kinds = {s.get("type", "stdio") for s in json.loads(mine)["mcpServers"].values()}
    assert {"stdio", "http"} <= kinds


def test_my_config_uses_expansion_somewhere(mine):
    assert "${" in mine
