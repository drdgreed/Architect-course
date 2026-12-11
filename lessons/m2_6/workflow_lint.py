"""Provided checker for a Claude Code GitHub Actions review workflow (M2.6 Lab 3).

Cost controls and inputs from https://code.claude.com/docs/en/github-actions (checked 2026-12-09):
`--max-turns` in claude_args, workflow timeouts, concurrency limits, secrets for credentials, the
`anthropics/claude-code-action@v1` reference. The read-only contents rule is this course's.
"""
from __future__ import annotations

import re
import shlex
from typing import List

ACTION = re.compile(r"^\s*-?\s*uses:\s*anthropics/claude-code-action@(\S+)", re.M)
FLOATING = re.compile(r"^\s*-?\s*uses:\s*\S+@(main|master|HEAD)\s*$", re.M)
SECRET_REF = re.compile(r"^\$\{\{\s*secrets\.[A-Za-z_][A-Za-z0-9_]*\s*\}\}$")
BARE_BASH = re.compile(r"^Bash\s*(\(\s*(\*+|:\*|\*:\*)?\s*\))?$")
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
# Triggers whose runs hold secrets and a write token while the event is about someone else's code.
RISKY_TRIGGERS = ("pull_request_target", "issue_comment", "workflow_run", "pull_request_review_comment",
                  "pull_request_review")
UNTRUSTED_REF = re.compile(r"refs/pull/|github\.head_ref|pull_request\.head|workflow_run\.head_|"
                           r"github\.event\.pull_request\.merge_commit_sha|github\.event\.issue\.number")


def _code(text: str) -> str:
    """The workflow without comment lines or trailing comments, so a rule cannot be met by a comment."""
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        lines.append(re.sub(r"\s#[^'\"]*$", "", line))
    return "\n".join(lines)


def _split_tools(raw: str) -> List[str]:
    """Split a tool list on commas and on spaces outside parentheses (the CLI accepts both)."""
    out, depth, cur = [], 0, ""
    for ch in raw:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if (ch == "," or ch.isspace()) and depth == 0:
            out.append(cur.strip("\"' "))
            cur = ""
        else:
            cur += ch
    out.append(cur.strip("\"' "))
    return [t for t in out if t]


def _claude_args(code: str) -> str:
    """The text of every claude_args value (inline, quoted or a block scalar); the whole file if none."""
    lines, found = code.splitlines(), []
    for i, line in enumerate(lines):
        m = re.match(r"^(\s*)-?\s*claude_args:\s*(.*)$", line)
        if not m:
            continue
        val = m.group(2).strip()
        if val[:1] in "|>":
            indent, block = len(m.group(1)), []
            for nxt in lines[i + 1:]:
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                block.append(nxt.strip())
            val = "\n".join(block)
        elif len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
            val = val[1:-1]
        found.append(val)
    return "\n".join(found) if found else code


def _allowed_tools(args_text: str):
    """Every tool rule after --allowedTools / --allowed-tools (the flag is variadic), or None if absent."""
    text = args_text.replace("\\\n", " ")
    try:
        toks = shlex.split(text)
    except ValueError:
        toks = text.split()
    rules, seen = [], False
    k = 0
    while k < len(toks):
        t = toks[k]
        if t in ("--allowedTools", "--allowed-tools") or t.startswith(("--allowedTools=", "--allowed-tools=")):
            seen = True
            if "=" in t:
                rules += _split_tools(t.split("=", 1)[1])
            k += 1
            while k < len(toks) and not toks[k].startswith("--"):
                rules += _split_tools(toks[k])
                k += 1
            continue
        k += 1
    return rules if seen else None


def lint_workflow(text: str) -> List[str]:
    p: List[str] = []
    code = _code(text)
    act = ACTION.search(code)
    if not act or not (act.group(1) == "v1" or re.fullmatch(r"[0-9a-f]{40}", act.group(1))):
        p.append("use anthropics/claude-code-action@v1 (or pin it to a full commit SHA)")
    if FLOATING.search(code):
        p.append("do not use a floating ref (@main, @master) for any action")
    if re.search(r"pull_request_target", code):
        p.append("never trigger on pull_request_target: it runs with secrets and a write token (pwn request)")
    risky = [t for t in RISKY_TRIGGERS if re.search(r"\b%s\b" % t, code)]
    if risky and UNTRUSTED_REF.search(code):
        p.append("%s runs with secrets and must not check out or read the pull request head (pwn request)" % risky[0])
    cred_present = re.search(r"(anthropic_api_key|claude_code_oauth_token):", code)
    if cred_present and re.search(r"^\s*-?\s*run:", code, re.M):
        p.append("a run: step shares a job with the credential: pull request code could read it; "
                 "put the credential job on its own, with no run: step")
    for m in re.finditer(r"uses:\s*actions/checkout@\S+", code):
        nxt = re.search(r"\n\s*-\s", code[m.end():])
        step = code[m.start():m.end() + (nxt.start() if nxt else len(code))]
        if not re.search(r"persist-credentials:\s*['\"]?false", step):
            p.append("set persist-credentials: false on every actions/checkout so the token is not left on disk")
            break
    if not re.search(r"^\s*permissions:", code, re.M):
        p.append("declare permissions: explicitly; a missing block gets the repository default token")
    if not re.search(r"^\s+timeout-minutes:\s*\d+", code, re.M):
        p.append("set timeout-minutes on the job")
    if not re.search(r"^concurrency:", code, re.M):
        p.append("set a concurrency group so runs cannot pile up")
    if not re.search(r"--max-turns\s+\d+", code):
        p.append("set --max-turns in claude_args")
    key = re.search(r"anthropic_api_key:\s*(.+)", code)
    oauth = re.search(r"claude_code_oauth_token:\s*(.+)", code)
    cred = (key or oauth)
    if not cred or not SECRET_REF.match(cred.group(1).strip().strip("\"'")):
        p.append("credential must be exactly ${{ secrets.NAME }}, never a literal secret")
    if re.search(r"sk-ant-[A-Za-z0-9_\-]{6,}", code):
        p.append("credential must come from ${{ secrets.NAME }}: a literal key is in the file")
    rules = _allowed_tools(_claude_args(code))
    if rules is None:
        p.append("set --allowedTools so the run has an explicit allowlist")
    else:
        if any(BARE_BASH.match(r) for r in rules):
            p.append("bare Bash in --allowedTools pre-approves every shell command")
        if WRITE_TOOLS & set(rules):
            p.append("a review job must not hold write tools in --allowedTools: %s" % sorted(WRITE_TOOLS & set(rules)))
    if "--dangerously-skip-permissions" in code:
        p.append("never skip permissions in CI")
    if re.search(r"^\s+contents:\s*write", code, re.M):
        p.append("review job should not need contents: write")
    if "write-all" in code:
        p.append("do not grant write-all permissions")
    return p
