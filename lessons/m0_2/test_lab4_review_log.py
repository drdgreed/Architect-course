# Acceptance tests for M0.2 Lab 4: the structural check that grades the FORM of review-log.md.
import pathlib

from review_log_check import check_review_log

SAMPLE = (pathlib.Path(__file__).parent / "sample_review_log.md").read_text()


def test_sample_log_passes():
    assert check_review_log(SAMPLE) == []


def test_too_few_findings():
    cut = SAMPLE.split("## Finding 3")[0] + "## Accountability" + SAMPLE.split("## Accountability")[1]
    assert any("need at least 3" in p for p in check_review_log(cut))


def test_a_finding_needs_evidence():
    bad = SAMPLE.replace("- Evidence: the slug is joined to a base folder path without checking it, so a title containing \"../\" could write outside that folder.\n",
                         "- Evidence:\n")
    assert any("'evidence'" in p for p in check_review_log(bad))


def test_unknown_category_is_rejected():
    assert any("not one of" in p for p in check_review_log(SAMPLE.replace("Category: risk", "Category: style")))


def test_owner_must_be_a_human():
    bad = SAMPLE.replace("A. Learner (author of the spec; approves the merge)", "Claude")
    assert any("must name a human" in p for p in check_review_log(bad))


def test_diff_must_have_been_read():
    assert any("Diff read" in p for p in check_review_log(SAMPLE.replace("Diff read: yes", "Diff read: no")))


def test_tests_run_must_be_stated():
    bad = SAMPLE.replace("- Tests run: pytest -q test_slugify.py gave 5 passed\n", "- Tests run:\n")
    assert any("Tests run" in p for p in check_review_log(bad))


def test_accountability_section_is_required():
    assert any("Accountability" in p for p in check_review_log(SAMPLE.split("## Accountability")[0]))


def test_a_log_of_only_risks_is_not_enough():
    all_risk = SAMPLE.replace("Category: wrong", "Category: risk").replace("Category: untested", "Category: risk")
    assert any("got wrong or left untested" in p for p in check_review_log(all_risk))
