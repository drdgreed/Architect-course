"""Governance artifacts and the architecture decision record (MLO-8, MLO-11, MLO-12).

These are structural checks on documents you write. They cannot judge whether your reasoning is good; a human
reviewer does that. They do catch templates left unfilled and the v0.1 mistake of asserting a legal tier as fact.
"""
import re

import pytest

from conftest import read_lab

DOCS = ["docs/governance/authority-table.md", "docs/governance/audit-log-spec.md", "docs/governance/risk-register.md",
        "docs/governance/eu-ai-act-tiers.md", "docs/adr-architecture.md", "docs/deployment/surface-and-runtime-adr.md",
        "docs/deployment/model-pinning.md"]
PLACEHOLDERS = re.compile(r"TODO|TBD|fill in|\[document\]|<[A-Z][A-Za-z ]+>|\(your name\)|lorem", re.I)


def table_rows(text):
    """Data rows of markdown tables (header and separator rows removed)."""
    rows = []
    for line in text.splitlines():
        if line.strip().startswith("|") and not re.match(r"^\s*\|[\s:|-]+\|\s*$", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append(cells)
    return rows


@pytest.mark.parametrize("path", DOCS)
def test_document_has_no_placeholders_or_empty_cells(path):
    text = read_lab(path)
    assert len(text) > 600, "too thin to be a finished document"
    assert not PLACEHOLDERS.search(text), PLACEHOLDERS.search(text).group(0)
    for row in table_rows(text):
        assert all(cell for cell in row), "empty table cell in %s: %s" % (path, row)


def test_authority_table_is_deny_by_default_with_working_tiers():
    text = read_lab("docs/governance/authority-table.md")
    low = text.lower()
    assert "deny" in low and "working assumption" in low
    rows = [r for r in table_rows(text) if len(r) >= 5]
    assert len(rows) >= 8
    joined = " ".join(" ".join(r) for r in rows).lower()
    for action in ("search_kb", "get_order", "draft_reply", "issue_refund", "cancel_order", "bulk_export"):
        assert action in joined, action
    amounts = [r for r in rows if "issue_refund" in r[0]]
    assert len(amounts) >= 3, "refund authority must depend on amount"
    for r in rows:
        if any(w in r[0] for w in ("issue_refund", "cancel_order", "draft_reply", "bulk_export")):
            assert re.search(r"\byes\b|confirm", " ".join(r), re.I), "a write's tier must be flagged for confirmation: %s" % r[0]
    assert re.search(r"bulk_export[^\n]*blocked", low)


def test_audit_log_spec_names_events_fields_pii_and_integrity():
    text = read_lab("docs/governance/audit-log-spec.md")
    low = text.lower()
    for field in ("actor", "action", "result", "trace_id", "model_id"):
        assert field in low, field
    for needle in ("hitl_decision", "escalation", "hash", "pii", "retention", "redact"):
        assert needle in low, needle
    assert len([r for r in table_rows(text) if len(r) == 3]) >= 6  # the events table


def test_risk_register_is_scored_mapped_and_owned():
    text = read_lab("docs/governance/risk-register.md")
    risks = [r for r in table_rows(text) if r and re.match(r"^R\d+$", r[0])]
    assert len(risks) >= 8
    assert all(re.search(r"LLM\d{2}|transparency", " ".join(r)) for r in risks)
    ids = " ".join(" ".join(r) for r in risks)
    for owasp in ("LLM01", "LLM02", "LLM06"):
        assert owasp in ids, owasp
    assert "residual" in text.lower() and "accepted" in text.lower()


def test_risk_register_carries_the_failure_mode_taxonomy():
    low = read_lab("docs/governance/risk-register.md").lower()
    assert "failure-mode" in low or "failure mode" in low
    for needle in ("retry", "circuit", "fallback", "checkpoint", "escalat", "cap"):
        assert needle in low, needle


def test_eu_ai_act_doc_records_working_tiers_not_legal_conclusions():
    text = read_lab("docs/governance/eu-ai-act-tiers.md")
    low = text.lower()
    assert "working assumption" in low and "counsel" in low and "transparency" in low
    for action in ("search_kb", "get_order", "draft_reply", "issue_refund", "cancel_order", "bulk_export"):
        assert action in low, action
    # The v0.1 error: every refund labelled high-risk as if settled. A line may say "high" only if it flags the assumption.
    for line in text.splitlines():
        if re.search(r"refund", line, re.I) and re.search(r"high-risk|high risk", line, re.I):
            assert re.search(r"working|assum|confirm|counsel|depends", line, re.I), line
    assert "what would change" in low


@pytest.mark.parametrize("path", ["docs/adr-architecture.md", "docs/deployment/surface-and-runtime-adr.md"])
def test_adr_has_the_required_parts(path):
    text = read_lab(path)
    for heading in ("Status", "Context", "Decision", "Alternatives", "Consequences"):
        assert re.search(r"^#+ .*%s" % heading, text, re.M | re.I) or ("**%s:**" % heading) in text, heading
    assert re.search(r"\*\*Status:\*\*\s*(Proposed|Accepted|Superseded)", text)
    assert re.search(r"\*\*Owner:\*\*\s*\w+(\s+\w+)+", text), "name an accountable owner"
    assert re.search(r"\*\*Date:\*\*\s*\d{4}-\d{2}-\d{2}", text)
    alts = text[re.search(r"^#+ .*Alternatives", text, re.M | re.I).end():]
    alts = alts.split("\n## ")[0]
    assert len([r for r in table_rows(alts)][1:]) >= 2 or len(table_rows(alts)) >= 3, "at least two real alternatives"


def test_architecture_adr_justifies_the_topology_against_a_single_agent_and_states_the_slo():
    low = read_lab("docs/adr-architecture.md").lower()
    assert "single agent" in low or "one augmented agent" in low
    assert "slo" in low and re.search(r"\d", low[low.index("slo"):low.index("slo") + 200])
    for needle in ("planner", "critic", "mcp", "memory", "hitl"):
        assert needle in low, needle


def test_surface_and_runtime_adr_compares_real_options():
    low = read_lab("docs/deployment/surface-and-runtime-adr.md").lower()
    assert ("bedrock" in low or "vertex" in low or "google cloud" in low or "foundry" in low)
    assert "agent sdk" in low and "managed agents" in low
    for needle in ("non-root", "spend", "egress"):
        assert needle in low, needle


def test_project_templates_exist():
    import os
    from conftest import PROJECT
    for name in ("adr.md", "review-log.md"):
        assert os.path.exists(os.path.join(PROJECT, "templates", name)), name
    log = open(os.path.join(PROJECT, "templates", "review-log.md")).read().lower()
    for needle in ("accountable owner", "plan-mode", "diff review", "acceptance tests do not check"):
        assert needle in log, needle
