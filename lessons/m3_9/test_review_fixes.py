"""Regression tests for review findings R-m3b-05, -19 and -26. They use the public functions only, so
a learner's own implementation is held to the same behaviour."""
import os
import shutil

import pytest

import accountability_check as a
import adr_check as adr
import handoff_check as h
import sla_lint as s

HERE = os.path.dirname(os.path.abspath(__file__))
GOOD = open(os.path.join(HERE, "fixtures", "good_accountability.md")).read()
OK = os.path.join(HERE, "fixtures", "handoff_ok")


# R-m3b-05
@pytest.mark.parametrize("claim", ["Answers are 100% correct.", "Answers are 100% correct", "Accuracy: 100%",
                                   "Answers are 100 percent accurate.", "Answers are 100 percent accurate"])
def test_sla_lint_flags_a_hundred_percent_claim(claim):
    found = s.lint_sla("C1. " + claim)
    assert [f.rule for f in found] == ["ABSOLUTE_QUALITY"]


def test_sla_lint_does_not_flag_a_measured_rate_with_hundred_in_it():
    assert s.lint_sla("C1. At least 95 percent of requests respond correctly on the reviewed set.") == []


@pytest.mark.parametrize("claim", ["The result is 100% safe in tests.", "The result is 100% safe.", "It is 100%",
                                   "It is 100 percent safe in tests."])
def test_adr_check_flags_a_hundred_percent_claim(claim):
    text = open(os.path.join(HERE, "fixtures", "good_adr.md")).read().replace(
        "We choose Option B. Owner: Head of Platform.", "We choose Option B. %s Owner: Head of Platform." % claim)
    assert "FALSE_CERTAINTY" in adr.check_adr(text)


# R-m3b-19
def test_gfm_alignment_separators_are_not_data_rows():
    t = GOOD.replace("|---|---|---|---|", "|:---|:---:|---:|:---|")
    assert a.check_accountability(t) == []


def test_human_roles_and_names_are_not_rejected():
    for who in ("Support Agent Lead Kim", "Model Risk Officer", "Ai Nguyen"):
        assert a.check_accountability(GOOD.replace("Finance approver", who)) == [], who


@pytest.mark.parametrize("machine", ["Copilot", "GPT", "Ci Pipeline", "Refund agent", "Claude"])
def test_machines_are_rejected(machine):
    got = a.check_accountability(GOOD.replace("Finance approver", machine))
    assert "NON_HUMAN_OWNER: Agent write action (money)" in got


# R-m3b-26
def test_links_checkboxes_and_code_are_not_placeholders(tmp_path):
    d = tmp_path / "pkg"
    shutil.copytree(OK, d)
    with open(d / "runbook.md", "a") as f:
        f.write("\nSee [the dashboard](https://example.test/dash) and tick [x] when done.\n"
                "```\nprint('<div>')\n```\n")
    assert h.check_package(str(d)) == []


def test_real_unfilled_fields_are_still_placeholders(tmp_path):
    d = tmp_path / "pkg"
    shutil.copytree(OK, d)
    with open(d / "runbook.md", "a") as f:
        f.write("\nOwner: [NAME]\n")
    assert "PLACEHOLDER: runbook.md" in h.check_package(str(d))
