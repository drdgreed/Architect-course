"""R6, R10: the runtime ADR and the review log. These checks are structural. A human grades the quality."""
import os
import re

import pytest


def read(lab_dir, rel):
    path = os.path.join(lab_dir, rel)
    assert os.path.exists(path), "%s is missing" % rel
    with open(path, encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture
def adr(lab_dir):
    return read(lab_dir, "adr.md")


@pytest.fixture
def log(lab_dir):
    return read(lab_dir, "review-log.md")


def test_adr_has_the_standard_sections_and_names_one_sub_capability(adr):
    for heading in ("Status", "Context", "Options", "Decision", "Consequences"):
        assert re.search(r"(?mi)^#{1,3}\s+%s\b" % heading, adr), "missing section: %s" % heading
    assert re.search(r"(?mi)^\**Sub-capability:?\**:?\s*\S+", adr)
    assert re.search(r"(?mi)^\**Accountable owner:?\**:?\s*(?!TBD|\[)\S+", adr)


def test_adr_weighs_all_three_runtimes_on_cost_latency_and_risk(adr):
    low = adr.lower()
    for runtime in ("subagent", "agent sdk", "managed agents"):
        assert runtime in low, runtime
    for axis in ("cost", "latency", "risk"):
        assert axis in low, axis
    options = re.search(r"(?is)^#{1,3}\s+Options\b(.*?)(?=^#{1,3}\s+Decision\b)", adr, re.M)
    assert options and len(re.findall(r"(?m)^#{3,4}\s+\S|^\d+\.\s+\S|^-\s+\*\*", options.group(1))) >= 3


def test_adr_decision_picks_one_option_and_says_what_would_change_it(adr):
    decision = re.search(r"(?is)^#{1,3}\s+Decision\b(.*?)(?=^#{1,3}\s+\w|\Z)", adr, re.M).group(1).lower()
    assert sum(name in decision for name in ("subagent", "agent sdk", "managed agents")) >= 1
    assert re.search(r"revisit|would change|trigger|reconsider", adr.lower())


def test_review_log_names_an_accountable_owner(log):
    m = re.search(r"(?mi)^\**Accountable owner:?\**:?\s*(.+)$", log)
    assert m and m.group(1).strip().strip("*") and not re.match(r"(?i)\s*(tbd|\[|todo|n/a)", m.group(1))


def test_review_log_has_at_least_three_findings_each_with_evidence_and_a_decision(log):
    findings = re.split(r"(?m)^###\s+F\d+", log)[1:]
    assert len(findings) >= 3
    for f in findings:
        assert re.search(r"(?mi)^\**Severity:?\**:?\s*(high|medium|low)", f)
        assert re.search(r"(?mi)^\**Evidence:?\**:?\s*\S.{9,}", f)
        assert re.search(r"(?mi)^\**Decision:?\**:?\s*(accepted|changed|rejected)", f)


def test_review_log_shows_review_not_rubber_stamping(log):
    decisions = re.findall(r"(?mi)^\**Decision:?\**:?\s*(accepted|changed|rejected)", log)
    assert any(d.lower() in ("changed", "rejected") for d in decisions), "at least one finding should lead to a change or a rejection"
