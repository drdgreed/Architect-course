"""Acceptance tests, M3.9 Lab 1. Synthetic case: Harbor & Pine Facilities Group (fictional)."""
import os

import sla_lint as s

HERE = os.path.dirname(os.path.abspath(__file__))


def text(name):
    return open(os.path.join(HERE, "fixtures", name)).read()


def by_clause(findings):
    d = {}
    for f in findings:
        d.setdefault(f.clause_id, set()).add(f.rule)
    return d


def test_draft_sla_flags_exactly_the_unsupportable_clauses():
    got = by_clause(s.lint_sla(text("harbor_pine_sla_draft.md")))
    assert got == {
        "C1": {"ABSOLUTE_QUALITY"},
        "C2": {"UNBOUNDED_LATENCY"},
        "C3": {"AVAILABILITY_NO_DEPENDENCY"},
        "C4": {"AUTONOMOUS_SPEND"},
        "C5": {"ZDR_CONFLICT"},
    }


def test_measured_clauses_pass():
    got = by_clause(s.lint_sla(text("harbor_pine_sla_draft.md")))
    for ok in ("C6", "C7", "C8"):
        assert ok not in got


def test_every_finding_says_what_would_resolve_it():
    for f in s.lint_sla(text("harbor_pine_sla_draft.md")):
        assert len(f.clarify) > 30 and f.quote


def test_rewrite_of_c1_and_c2_passes():
    fixed = ("C1. Answer correctness is measured weekly on a fixed set of 300 reviewed cases, "
             "target at least 90 percent rated correct by a human reviewer.\n"
             "C2. The p95 response time is at most 6 seconds, measured at the gateway each month.\n")
    assert s.lint_sla(fixed) == []


def test_availability_with_stated_dependency_passes():
    t = "C9. The assistant is available 99.9% of the time, excluding outages of the upstream model provider.\n"
    assert s.lint_sla(t) == []


def test_discovery_notes_contain_an_absolute_the_sponsor_asked_for():
    f = s.lint_sla(text("harbor_pine_discovery_notes.md"))
    assert any(x.rule == "ABSOLUTE_QUALITY" for x in f)


def test_headings_and_blank_lines_are_ignored():
    assert s.lint_sla("# Title\n\n## Sub\n") == []


# R2-m3b-08
def _rules(line):
    return {f.rule for f in s.lint_sla(line)}


def test_common_wordings_of_the_same_claims_are_still_flagged():
    assert "ABSOLUTE_QUALITY" in _rules("C1. The assistant will never give an incorrect answer to 100% of requests.")
    assert "ABSOLUTE_QUALITY" in _rules("C1. The assistant answers 100% of requests correctly.")
    assert "UNBOUNDED_LATENCY" in _rules("C2. All responses arrive within 3 seconds.")
    assert "UNBOUNDED_LATENCY" in _rules("C3. The assistant responds in under 3 seconds.")
    assert "AUTONOMOUS_SPEND" in _rules("C4. The assistant approves maintenance spend up to $10,000 with no human review.")


def test_a_measured_rate_below_one_hundred_is_not_flagged():
    assert _rules("C1. At least 95 percent of requests are answered correctly.") == set()
    assert _rules("C2. 99% of responses arrive within 3 seconds at p95.") == set()
