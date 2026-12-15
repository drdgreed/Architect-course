"""Acceptance tests, M3.9 Lab 4. Who answers for AI-generated code and agent actions."""
import os

import accountability_check as a

HERE = os.path.dirname(os.path.abspath(__file__))
GOOD = open(os.path.join(HERE, "fixtures", "good_accountability.md")).read()


def test_good_table_passes():
    assert a.check_accountability(GOOD) == []


def test_missing_class_reported():
    t = "\n".join(l for l in GOOD.splitlines() if "Eval gate override" not in l)
    assert "MISSING_CLASS: Eval gate override" in a.check_accountability(t)


def test_an_ai_cannot_be_the_accountable_role():
    t = GOOD.replace("Finance approver", "Refund agent")
    assert "NON_HUMAN_OWNER: Agent write action (money)" in a.check_accountability(t)


def test_reviewer_must_differ_from_accountable_person():
    t = GOOD.replace("| Engineer who opens the pull request | Second engineer |",
                     "| Engineer who opens the pull request | Engineer who opens the pull request |")
    assert "SAME_REVIEWER: AI-generated code merged" in a.check_accountability(t)


def test_blank_evidence_is_incomplete():
    t = GOOD.replace("Written override record naming the person", "")
    assert any(p.startswith("INCOMPLETE_ROW") for p in a.check_accountability(t))


# R2-m3b-07
