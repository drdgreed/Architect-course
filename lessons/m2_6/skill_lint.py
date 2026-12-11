"""Provided checker for SKILL.md files (M2.6 Lab 1). Learners do not edit it.

Field names and limits from https://code.claude.com/docs/en/skills (checked 2026-12-09). The
side-effect rule is this course's, not Anthropic's.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

SIDE_EFFECT_WORDS = re.compile(r"\b(refund|deploy|push|delete|send|publish|pay)\b", re.I)
RISKY_INJECTION = re.compile(r"!`[^`]*\b(rm|curl|wget|git push|sudo)\b", re.I)


def parse_skill(text: str) -> Tuple[Dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with --- frontmatter")
    try:
        end = lines[1:].index("---") + 1
    except ValueError:
        raise ValueError("frontmatter is not closed with ---")
    fm: Dict[str, str] = {}
    for line in lines[1:end]:
        if line.strip() and ":" in line and not line.startswith(" "):
            k, _, v = line.partition(":")
            fm[k.strip()] = v.strip()
    return fm, "\n".join(lines[end + 1:])


def lint_skill(text: str) -> List[str]:
    try:
        fm, body = parse_skill(text)
    except ValueError as exc:
        return [str(exc)]
    problems: List[str] = []
    desc = fm.get("description", "")
    if len(desc) < 40:
        problems.append("description must say what the skill does and when to use it (40+ characters)")
    if len(desc) + len(fm.get("when_to_use", "")) > 1536:
        problems.append("description plus when_to_use is truncated above 1,536 characters")
    if not re.search(r"\buse (when|for|after|before)\b", desc, re.I):
        problems.append("description should say when to use it, for example 'Use when ...'")
    tools = fm.get("allowed-tools", "")
    if not tools:
        problems.append("set allowed-tools so the skill pre-approves only what it needs")
    elif re.search(r"(^|[ ,\[])Bash($|[ ,\]])", tools):
        problems.append("bare Bash in allowed-tools pre-approves every command: scope it, e.g. Bash(git diff *)")
    if "agent" in fm and fm.get("context") != "fork":
        problems.append("agent only applies with context: fork")
    if SIDE_EFFECT_WORDS.search(desc + body) and fm.get("disable-model-invocation") != "true":
        problems.append("a skill with side effects should set disable-model-invocation: true")
    if len(body.splitlines()) > 500:
        problems.append("keep SKILL.md under 500 lines; move reference material to separate files")
    if RISKY_INJECTION.search(body):
        problems.append("dynamic context (!`cmd`) must be read-only: no rm, curl, wget, sudo or git push")
    return problems
