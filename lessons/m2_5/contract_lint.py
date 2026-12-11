"""Provided checker for orchestration contracts (M2.5 Lab 4). JSON form so it runs offline.

A contract is at once an implementation spec, a test spec and an audit artifact. The section list is
this course's (spec M2.5, mLO-2.5c); it is not an Anthropic format.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List

SECTIONS = ["id", "input", "output", "failure_modes", "hitl_triggers", "sla", "audit_logging", "trust_boundary"]


def missing_sections(c: Dict[str, Any]) -> List[str]:
    return [s for s in SECTIONS if not c.get(s)]


def lint_contract(c: Dict[str, Any]) -> List[str]:
    problems = ["missing section: %s" % s for s in missing_sections(c)]
    inp, out = c.get("input") or {}, c.get("output") or {}
    if not isinstance(inp, dict) or not isinstance(out, dict):
        return problems + ["input and output must be objects"]
    if inp and (not isinstance(inp.get("schema", {}), dict) or len(inp.get("schema", {})) < 2
                or not inp.get("required")):
        problems.append("input needs at least 2 schema fields and a required list")
    if out and (not out.get("schema") or not out.get("guarantees")):
        problems.append("output needs a schema and at least 1 guarantee")
    fm = c.get("failure_modes") or []
    if fm and (not isinstance(fm, list) or len(fm) < 2 or any(
            not isinstance(f, dict) or not f.get("type") or not f.get("recovery") for f in fm)):
        problems.append("failure_modes needs at least 2 entries, each with type and recovery")
    hi = c.get("hitl_triggers") or []
    if hi and (not isinstance(hi, list) or any(
            not isinstance(h, dict) or not h.get("condition") or not h.get("action") for h in hi)):
        problems.append("each hitl trigger needs condition and action")
    sla = c.get("sla") or {}
    if sla and not isinstance(sla, dict):
        problems.append("sla must be an object")
    elif sla and not (sla.get("max_latency_p95_ms") and sla.get("max_cost_usd")):
        problems.append("sla needs max_latency_p95_ms and max_cost_usd")
    elif sla:
        for key in ("max_latency_p95_ms", "max_cost_usd"):
            v = sla[key]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
                problems.append("sla.%s must be a finite number above zero" % key)
    return problems


def _slug(text: str, limit: int = 48) -> str:
    return re.sub(r"\W+", "_", str(text).lower(), flags=re.ASCII).strip("_")[:limit].rstrip("_")


def derive_test_names(c: Dict[str, Any]) -> List[str]:
    raw = []
    for g in (c.get("output") or {}).get("guarantees", []):
        raw.append("test_guarantee_" + _slug(g))
    for f in c.get("failure_modes", []):
        raw.append("test_failure_" + _slug(f["type"]))
    for h in c.get("hitl_triggers", []):
        raw.append("test_hitl_" + _slug(h["condition"]))
    names, seen = [], {}
    for n in raw:  # valid identifiers, and two long names with the same prefix stay distinct
        seen[n] = seen.get(n, 0) + 1
        names.append(n if seen[n] == 1 else "%s_%d" % (n, seen[n]))
    return names
