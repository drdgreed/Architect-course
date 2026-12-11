"""Provided decision table for FA-2.6 (M2.6). A course heuristic built from the Claude Code docs'
own guidance: facts to CLAUDE.md, procedures to skills, isolation to subagents, guarantees to hooks,
external systems to MCP, distribution to plugins, enforcement to managed settings."""
from __future__ import annotations

KEYS = ("org_must_enforce", "must_always_run", "needs_external_system", "needs_isolation_or_tool_limit",
        "is_procedure", "is_fact_or_convention", "distribute_to_many")


def choose_extension_point(need):
    missing = [k for k in KEYS if k not in need]
    if missing:
        raise ValueError("missing: %s" % missing)
    if need["org_must_enforce"]:
        primary = "managed_settings"
    elif need["must_always_run"]:
        primary = "hook"
    elif need["needs_external_system"]:
        primary = "mcp"
    elif need["needs_isolation_or_tool_limit"]:
        primary = "subagent"
    elif need["is_procedure"]:
        primary = "skill"
    elif need["is_fact_or_convention"]:
        primary = "claude_md"
    else:
        raise ValueError("describe the need: none of the categories applies")
    return {"primary": primary, "package_as_plugin": bool(need["distribute_to_many"]) and primary != "managed_settings"}
