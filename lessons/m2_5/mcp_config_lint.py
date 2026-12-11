"""Provided checker for a project `.mcp.json` (M2.5 Lab 1). Learners do not edit it.

Rules come from https://code.claude.com/docs/en/mcp (checked 2026-12-09): scopes and `.mcp.json`
format, `${VAR}` and `${VAR:-default}` expansion, HTTP as the supported remote transport with SSE
deprecated, and credential variables read as empty in a remote server's url and headers.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List
from urllib.parse import urlparse

CREDENTIAL_VARS = {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "AWS_BEARER_TOKEN_BEDROCK"}
VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-[^}]*)?\}")
SECRET_LOOKING = re.compile(r"(bearer\s+[A-Za-z0-9._\-]{12,}|sk-[A-Za-z0-9\-_]{10,}|ghp_[A-Za-z0-9]{10,})", re.I)


URL_SECRET_PARAM = re.compile(r"[?&](api[_-]?key|access[_-]?token|token|secret|password|key)=([^&#\s]+)", re.I)
SECRET_FLAG = re.compile(r"^--?(api[_-]?key|access[_-]?token|token|secret|password|auth\w*|key)$", re.I)
SECRET_NAME = re.compile(r"key|token|secret|passw|auth|credential", re.I)
# A secret-named env or header value must be one variable, optionally after a scheme word: nothing literal beside it.
VAR_ONLY = re.compile(r"(?:(?:Bearer|Basic|Token)\s+)?\$\{[A-Za-z_][A-Za-z0-9_]*(?::-)?\}", re.I)
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _strings(server: Dict[str, Any]):
    for section in ("headers", "env"):
        sec = server.get(section) or {}
        if isinstance(sec, dict):
            for k, v in sec.items():
                yield section, k, str(v)
    args = server.get("args") or []
    if isinstance(args, list):
        for i, v in enumerate(args):
            yield "args", str(i), str(v)
    if isinstance(server.get("url"), str):
        yield "url", "url", server["url"]


def _flagged_literals(server: Dict[str, Any]):
    """Secrets that the plain pattern misses: a value after a secret-named flag, or in a url query."""
    args = server.get("args") or []
    if isinstance(args, list):
        for i, v in enumerate(args):
            if isinstance(v, str) and SECRET_FLAG.match(v.split("=", 1)[0]):
                value = v.split("=", 1)[1] if "=" in v else (str(args[i + 1]) if i + 1 < len(args) else "")
                if value and not VAR.search(value):
                    yield "args", v.split("=", 1)[0]
    if isinstance(server.get("url"), str):
        for m in URL_SECRET_PARAM.finditer(server["url"]):
            if not VAR.search(m.group(2)):
                yield "url", m.group(1)


def _remote_url_ok(url: str) -> bool:
    if url.startswith("${"):
        return True
    parsed = urlparse(url)
    if parsed.scheme == "https" and parsed.hostname:
        return True
    return parsed.scheme == "http" and parsed.hostname in LOCAL_HOSTS


def lint_mcp_json(text: str) -> List[str]:
    problems: List[str] = []
    try:
        data = json.loads(text)
    except ValueError as exc:
        return ["not valid JSON: %s" % exc]
    if not isinstance(data, dict):
        return ["top-level value must be a JSON object"]
    servers = data.get("mcpServers")
    if not isinstance(servers, dict) or not servers:
        return ["top-level mcpServers object is required"]
    for name, s in servers.items():
        if not isinstance(s, dict):
            problems.append("%s: server entry must be an object" % name)
            continue
        kind = s.get("type", "stdio" if "command" in s else "")
        if kind == "sse":
            problems.append("%s: SSE transport is deprecated, use http" % name)
        elif kind == "http":
            url = s.get("url", "")
            if not url or not isinstance(url, str):
                problems.append("%s: http server needs a url" % name)
            elif not _remote_url_ok(url):
                problems.append("%s: remote url must be https (or start with a ${VAR})" % name)
            for var in VAR.findall(url if isinstance(url, str) else ""):
                if var in CREDENTIAL_VARS:
                    problems.append("%s: %s is read as empty in a remote url" % (name, var))
        elif kind == "stdio":
            if not s.get("command"):
                problems.append("%s: stdio server needs a command" % name)
        else:
            problems.append("%s: set type to http or stdio" % name)
        for section, key in _flagged_literals(s):
            msg = "%s: %s.%s looks like a literal secret, use ${VAR}" % (name, section, key)
            if msg not in problems:
                problems.append(msg)
        for section, key, value in _strings(s):
            if section in ("env", "headers") and SECRET_NAME.search(key) and value.strip() \
                    and not VAR_ONLY.fullmatch(value.strip()):
                msg = "%s: %s.%s holds a literal secret or mixes one with a variable, use exactly ${VAR}" % (name, section, key)
                if msg not in problems:
                    problems.append(msg)
            if SECRET_LOOKING.search(VAR.sub("", value)):
                msg = "%s: %s.%s looks like a literal secret, use ${VAR}" % (name, section, key)
                if msg not in problems:
                    problems.append(msg)
            for var in VAR.findall(value):
                if kind == "http" and section == "headers" and var in CREDENTIAL_VARS:
                    problems.append("%s: %s is read as empty in remote headers, use another name" % (name, var))
    return problems
