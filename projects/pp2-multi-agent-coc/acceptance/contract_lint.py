"""Provided checker for orchestration contracts (M2.5 Lab 4). JSON form so it runs offline.

A contract is at once an implementation spec, a test spec and an audit artifact. The section list is
this course's (spec M2.5, mLO-2.5c); it is not an Anthropic format.
"""
from __future__ import annotations

from typing import Any, Dict, List

SECTIONS = ["id", "input", "output", "failure_modes", "hitl_triggers", "sla", "audit_logging", "trust_boundary"]


def missing_sections(c: Dict[str, Any]) -> List[str]:
    return [s for s in SECTIONS if not c.get(s)]


def lint_contract(c: Dict[str, Any]) -> List[str]:
    problems = ["missing section: %s" % s for s in missing_sections(c)]
    inp, out = c.get("input") or {}, c.get("output") or {}
    if not isinstance(inp, dict) or not isinstance(out, dict):
        return problems + ["input and output must be objects"]
    if inp and (len(inp.get("schema", {})) < 2 or not inp.get("required")):
        problems.append("input needs at least 2 schema fields and a required list")
    elif inp and not set(inp["required"]) <= set(inp.get("schema", {})):
        problems.append("every required input field must be in the schema")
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
    if sla and (not isinstance(sla, dict) or not (sla.get("max_latency_p95_ms") and sla.get("max_cost_usd"))):
        problems.append("sla needs max_latency_p95_ms and max_cost_usd")
    return problems


def derive_test_names(c: Dict[str, Any]) -> List[str]:
    names = []
    for g in (c.get("output") or {}).get("guarantees", []):
        names.append("test_guarantee_" + "_".join(g.lower().split())[:48])
    for f in c.get("failure_modes", []):
        names.append("test_failure_" + f["type"])
    for h in c.get("hitl_triggers", []):
        names.append("test_hitl_" + "_".join(h["condition"].lower().split())[:48])
    return names
