"""Acceptance tests, M3.9 Lab 2. ADR anatomy and false certainty."""
import os

import adr_check as a

HERE = os.path.dirname(os.path.abspath(__file__))


def fx(name):
    return open(os.path.join(HERE, "fixtures", name)).read()


def test_good_adr_has_no_problems():
    assert a.check_adr(fx("good_adr.md")) == []


def test_bad_adr_reports_each_failure():
    p = a.check_adr(fx("bad_adr_certainty.md"))
    for code in ("FALSE_CERTAINTY", "FEW_OPTIONS", "EMPTY_RESIDUAL_RISK", "VAGUE_REVISIT_TRIGGER"):
        assert code in p, code


def test_missing_stakeholder_constraints_section_is_reported():
    t = fx("good_adr.md").replace("## Stakeholder constraints", "## Notes")
    assert "MISSING_SECTION: Stakeholder constraints" in a.check_adr(t)


def test_constraints_section_that_says_none_is_empty():
    t = fx("good_adr.md")
    start = t.index("## Stakeholder constraints")
    end = t.index("## Options considered")
    t = t[:start] + "## Stakeholder constraints\nNone.\n\n" + t[end:]
    assert "EMPTY_CONSTRAINTS" in a.check_adr(t)


def test_missing_owner_is_reported():
    t = fx("good_adr.md").replace("Owner: Head of Platform\n", "").replace(" Owner: Head of Platform.", "")
    assert "NO_OWNER" in a.check_adr(t)


def test_bad_status_is_reported():
    assert "BAD_STATUS" in a.check_adr(fx("good_adr.md").replace("Status: Proposed", "Status: Done"))


def test_certainty_words_in_the_decision_are_caught():
    t = fx("good_adr.md").replace("We choose Option B.", "We choose Option B, which guarantees compliance.")
    assert "FALSE_CERTAINTY" in a.check_adr(t)


def test_certainty_word_in_context_is_not_a_false_certainty_finding():
    t = fx("good_adr.md").replace("Legal requires", "Legal says tenant data must never be retained; Legal requires")
    assert "FALSE_CERTAINTY" not in a.check_adr(t)


# R2-m3b-09
def _replace_section(t, name, body):
    start = t.index("## " + name)
    end = t.find("\n## ", start + 3)
    end = len(t) if end == -1 else end
    return t[:start] + "## " + name + "\n" + body + "\n" + t[end:]


def test_empty_sections_and_vague_trigger_are_reported():
    t = fx("good_adr.md")
    assert "EMPTY_SECTION: Decision" in a.check_adr(_replace_section(t, "Decision", ""))
    assert "EMPTY_SECTION: Context" in a.check_adr(_replace_section(t, "Context", "TBD."))
    assert "EMPTY_SECTION: Consequences" in a.check_adr(_replace_section(t, "Consequences", "None."))
    assert "VAGUE_REVISIT_TRIGGER" in a.check_adr(_replace_section(t, "Revisit trigger", "Revisit in Q3."))


def test_owner_must_be_in_the_header_and_status_must_be_exact():
    t = fx("good_adr.md")
    no_header_owner = t.replace("Owner: Head of Platform\n", "", 1)
    assert "NO_OWNER" in a.check_adr(no_header_owner)       # the Decision prose still says "Owner: ..."
    assert "BAD_STATUS" in a.check_adr(t.replace("Status: Proposed", "Status: Accepted-ish"))


def test_star_and_numbered_options_count():
    t = fx("good_adr.md").replace("- Option", "* Option")
    assert "FEW_OPTIONS" not in a.check_adr(t)
