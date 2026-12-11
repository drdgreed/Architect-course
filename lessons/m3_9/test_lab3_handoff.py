"""Acceptance tests, M3.9 Lab 3. Handoff package completeness."""
import os
import shutil

import pytest

import handoff_check as h

HERE = os.path.dirname(os.path.abspath(__file__))
OK = os.path.join(HERE, "fixtures", "handoff_ok")


@pytest.fixture
def pkg(tmp_path):
    d = tmp_path / "pkg"
    shutil.copytree(OK, d)
    return d


def test_complete_package_passes():
    assert h.check_package(OK) == []


def test_each_missing_file_is_reported(pkg):
    for f in h.FILES:
        os.remove(pkg / f)
        assert f"MISSING_FILE: {f}" in h.check_package(str(pkg))
        shutil.copy(os.path.join(OK, f), pkg / f)


def test_placeholder_text_is_rejected(pkg):
    (pkg / "rollback.md").write_text("# Rollback\nTBD: to be written once the previous model version is known to everyone.\n")
    assert "PLACEHOLDER: rollback.md" in h.check_package(str(pkg))


def test_runbook_needs_the_four_headings(pkg):
    t = (pkg / "runbook.md").read_text().replace("## Diagnosis", "## Notes")
    (pkg / "runbook.md").write_text(t)
    assert "RUNBOOK_MISSING_HEADING: Diagnosis" in h.check_package(str(pkg))


def test_escalation_needs_a_response_time_and_a_role(pkg):
    (pkg / "escalation.md").write_text("# Escalation\nTell somebody if something seems wrong with the assistant at any point in the week please.\n")
    p = h.check_package(str(pkg))
    assert "ESCALATION_NO_RESPONSE_TIME" in p and "ESCALATION_NO_NAMED_ROLE" in p


def test_rollback_must_name_the_previous_model(pkg):
    (pkg / "rollback.md").write_text("# Rollback\nRedeploy the old container image and check that the tests pass again before closing the incident.\n")
    assert "ROLLBACK_NO_PREVIOUS_MODEL" in h.check_package(str(pkg))


def test_migration_plan_needs_a_date_and_an_owner(pkg):
    (pkg / "model-migration.md").write_text("# Migration\nWe will check the vendor page now and then and move to a newer model when that seems wise to the team.\n")
    p = h.check_package(str(pkg))
    assert "MIGRATION_NO_DATE" in p and "MIGRATION_NO_OWNER" in p


def test_dependencies_need_an_owner_column(pkg):
    (pkg / "dependencies.md").write_text("# Dependencies\nThe assistant depends on the model provider, the knowledge base index and the work-order system for its daily work.\n")
    assert "DEPENDENCIES_NO_OWNER_COLUMN" in h.check_package(str(pkg))


def test_eval_plan_needs_quality_latency_percentile_and_cost(pkg):
    (pkg / "eval-and-monitoring.md").write_text("# Eval\nWe will keep an eye on how the assistant is doing and look at it from time to time as a team.\n")
    p = h.check_package(str(pkg))
    assert {"EVAL_NO_QUALITY", "EVAL_NO_PERCENTILE", "EVAL_NO_COST"} <= set(p)
