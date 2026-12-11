"""CU-3.5 acceptance tests: reading an ADR and an SLA clause. All text here is synthetic."""
import pytest

from clause_reader import (REQUIRED, absolutes_in, adr_sections, flag_clause, missing_sections,
                           states_a_rate, status)

ADR = """# ADR-7: Cache the policy text

Status: Accepted
Owner: Platform lead

## Context
Support replies reuse the same policy text on every call.

## Stakeholder constraints
- Finance wants spend under a stated cap.

## Options considered
- Cache the policy prefix
- Do nothing

## Decision
Cache the prefix with a five-minute lifetime.

### A sub-note
This line sits under Decision.

## Consequences
Lower cost on busy hours; a cold start is slower.

## Residual risk
A stale policy could be served for up to five minutes after an edit.

## Revisit trigger
Revisit if the hit rate stays under 30 percent for 14 days.
"""


def test_adr_sections_maps_headings_to_their_text():
    s = adr_sections(ADR)
    assert list(s) == ["Context", "Stakeholder constraints", "Options considered", "Decision", "Consequences",
                       "Residual risk", "Revisit trigger"]
    assert s["Context"] == "Support replies reuse the same policy text on every call."
    assert s["Options considered"].splitlines() == ["- Cache the policy prefix", "- Do nothing"]


def test_a_third_level_heading_stays_inside_its_section():
    assert "A sub-note" not in adr_sections(ADR) and "This line sits under Decision." in adr_sections(ADR)["Decision"]


def test_text_before_the_first_heading_is_ignored():
    assert "ADR-7" not in " ".join(adr_sections(ADR).values())


def test_a_complete_adr_has_no_missing_sections():
    assert missing_sections(ADR) == []


def test_missing_sections_come_back_in_the_standard_order():
    cut = ADR.replace("## Residual risk", "## Notes").replace("## Context", "## Background")
    assert missing_sections(cut) == ["Context", "Residual risk"]
    assert missing_sections("") == REQUIRED


def test_status_is_the_word_after_the_label_or_none():
    assert status(ADR) == "Accepted"
    assert status("no status here") is None
    assert status("Status: Superseded by ADR-9") == "Superseded"


@pytest.mark.parametrize("clause,found", [
    ("The assistant will never give an incorrect answer.", ["never"]),
    ("We guarantee 100% accuracy every time.", ["guarantee", "100%", "every time"]),
    ("Nevertheless, replies are reviewed weekly.", []),
    ("Responses are usually correct.", []),
])
def test_absolutes_are_found_as_whole_words(clause, found):
    assert absolutes_in(clause) == found


def test_a_rate_is_a_percentile_or_an_at_least_figure():
    assert states_a_rate("p95 latency under 8 seconds")
    assert states_a_rate("At least 95 percent of replies cite a policy line.")
    assert states_a_rate("at least 99.5% of requests succeed")
    assert not states_a_rate("The assistant answers quickly.")


def test_an_absolute_with_no_rate_is_flagged():
    assert flag_clause("The assistant will never give an incorrect answer.") == "ABSOLUTE_QUALITY"


def test_an_absolute_that_also_states_a_rate_is_not_flagged():
    assert flag_clause("The assistant will never exceed p95 latency of 8 seconds.") is None


def test_a_measured_clause_with_no_absolute_is_not_flagged():
    assert flag_clause("At least 92 percent of answers are rated correct in the monthly review.") is None


# R-LA-23
def test_status_does_not_run_across_lines():
    assert status("Status:\n\n## Context") is None
    assert status("Status: Accepted\n") == "Accepted"


def test_seven_bare_headings_are_not_a_complete_adr():
    bare = "\n".join("## " + s for s in REQUIRED)
    assert missing_sections(bare) == list(REQUIRED)


def test_a_heading_inside_a_code_fence_is_not_a_section():
    md = "## Context\ntext\n```\n## Decision\nnot a heading\n```\n"
    assert "Decision" not in adr_sections(md)


def test_a_clause_with_an_upper_bound_rate_is_not_flagged():
    assert flag_clause("Every answer is cited, with at most 1 percent unsupported.") is None
    assert flag_clause("Every answer is correct.") == "ABSOLUTE_QUALITY"


# R2-lanes-a-27: a repeated heading adds to the first section, it does not wipe it.
def test_a_repeated_empty_heading_does_not_wipe_the_first_body():
    md = "## Decision\nUse the cache.\n\n## Context\nWhy.\n\n## Decision\n"
    assert adr_sections(md)["Decision"] == "Use the cache."
