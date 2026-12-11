"""Provided checker for a plugin directory and a managed-settings file (M2.6 Lab 4).

Layout rules from https://code.claude.com/docs/en/plugins/create and /plugins/components (checked
2026-12-09): the manifest is `.claude-plugin/plugin.json` and only it goes inside `.claude-plugin/`;
skills/, agents/ and hooks/hooks.json sit at the plugin root; plugin agents ignore permissionMode,
hooks and mcpServers. Managed-settings keys from https://code.claude.com/docs/en/permissions and
/hooks. Which keys an organization should enforce is a course exercise, not an Anthropic list.
"""
from __future__ import annotations

import json
import os
import re
from typing import List

IGNORED_IN_PLUGIN_AGENTS = {"permissionMode", "hooks", "mcpServers", "initialPrompt"}


def lint_plugin(root: str) -> List[str]:
    p: List[str] = []
    manifest = os.path.join(root, ".claude-plugin", "plugin.json")
    if not os.path.exists(manifest):
        return ["missing .claude-plugin/plugin.json"]
    try:
        meta = json.load(open(manifest, encoding="utf-8"))
    except (ValueError, RecursionError):
        return ["plugin.json is not valid JSON"]
    if not isinstance(meta, dict):
        return ["plugin.json must be a JSON object"]
    name = meta.get("name", "")
    if not name or " " in name:
        p.append("plugin.json needs a name with no spaces")
    stray = [f for f in os.listdir(os.path.join(root, ".claude-plugin")) if f != "plugin.json"]
    if stray:
        p.append("only plugin.json belongs in .claude-plugin/: %s" % sorted(stray))
    skills = [d for d in os.listdir(os.path.join(root, "skills"))] if os.path.isdir(os.path.join(root, "skills")) else []
    if not any(os.path.exists(os.path.join(root, "skills", d, "SKILL.md")) for d in skills):
        p.append("add at least one skills/<name>/SKILL.md")
    agents_dir = os.path.join(root, "agents")
    agents = [f for f in os.listdir(agents_dir) if f.endswith(".md")] if os.path.isdir(agents_dir) else []
    if not agents:
        p.append("add at least one agents/<name>.md")
    for f in agents:
        parts = open(os.path.join(agents_dir, f), encoding="utf-8").read().split("---")
        if len(parts) < 3 or parts[0].strip():
            p.append("%s has no --- frontmatter block" % f)
            continue
        head = parts[1]
        keys = {line.split(":")[0].strip() for line in head.splitlines() if ":" in line}
        if keys & IGNORED_IN_PLUGIN_AGENTS:
            p.append("%s sets %s, which plugin agents ignore" % (f, sorted(keys & IGNORED_IN_PLUGIN_AGENTS)))
    hooks_path = os.path.join(root, "hooks", "hooks.json")
    if not os.path.exists(hooks_path):
        p.append("add hooks/hooks.json")
    else:
        try:
            cfg = json.load(open(hooks_path, encoding="utf-8"))
        except (ValueError, RecursionError):
            return p + ["hooks/hooks.json is not valid JSON"]
        if not isinstance(cfg, dict) or not isinstance(cfg.get("hooks", {}), dict):
            return p + ["hooks/hooks.json must be a JSON object with a hooks object"]
        pre = cfg.get("hooks", {}).get("PreToolUse", [])
        if not isinstance(pre, list) or not pre:
            p.append("hooks.json needs a PreToolUse entry")
            pre = []
        for entry in pre:
            if not isinstance(entry, dict) or not isinstance(entry.get("hooks", []), list):
                p.append("each PreToolUse entry must be an object with a hooks list")
                continue
            for h in entry.get("hooks", []):
                if not isinstance(h, dict):
                    p.append("each hook must be a JSON object")
                    continue
                cmd = h.get("command", "")
                if "${CLAUDE_PLUGIN_ROOT}" not in cmd:
                    p.append("hook command must locate its script with ${CLAUDE_PLUGIN_ROOT}")
                if h.get("onFailure") != "block":
                    p.append("a guard hook should set onFailure: block")
    return p


def lint_managed_settings(text: str) -> List[str]:
    p: List[str] = []
    try:
        cfg = json.loads(text)
    except (ValueError, RecursionError):
        return ["managed settings are not valid JSON"]
    if not isinstance(cfg, dict):
        return ["managed settings must be a JSON object"]
    perms = cfg.get("permissions", {})
    if not isinstance(perms, dict):
        return ["permissions must be a JSON object"]
    if perms.get("disableBypassPermissionsMode") != "disable":
        p.append("set permissions.disableBypassPermissionsMode to disable")
    if perms.get("disableAutoMode") != "disable":
        p.append("set permissions.disableAutoMode to disable")
    deny = perms.get("deny", [])
    deny = deny if isinstance(deny, list) else []
    if not any(re.search(r"(^|[(\s])rm\b|\bforce\b|\breset\b", r) for r in deny if isinstance(r, str)):
        p.append("add a deny rule for a destructive command: deny rules cannot be overridden by hooks or allow rules")
    if cfg.get("allowManagedPermissionRulesOnly") is not True:
        p.append("set allowManagedPermissionRulesOnly if teams must not add their own allow rules")
    if cfg.get("allowManagedHooksOnly") is True and not cfg.get("enabledPlugins"):
        p.append("allowManagedHooksOnly blocks plugin hooks unless the plugin is force-enabled in enabledPlugins")
    return p
