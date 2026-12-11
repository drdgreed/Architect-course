# Acceptance tests for ST-PP3.3: a multi-region (or durable) deployment plan as a design with a testable checklist.
# Reads plan_lint.py, deploy_plan.json and deployment-plan.md from LAB_DIR. fixtures/good_plan.json is provided.
# Nothing here calls a cloud API; one test checks that the lint module cannot.
import copy
import datetime
import json
import os
import re

import pytest

import plan_lint as pl

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.environ["LAB_DIR"]


# A fixed date, so the pack does not start failing when a drill in the fixture passes the recency window.
FIXED_TODAY = datetime.date(2026, 12, 9)


def _lint(plan, today=FIXED_TODAY):
    return pl.lint(plan, today=today)


def good():
    with open(os.path.join(HERE, "fixtures", "good_plan.json")) as f:
        return json.load(f)


def codes(plan):
    return {f["code"] for f in _lint(plan)}


def test_the_provided_good_plan_lints_clean():
    assert _lint(good()) == []


def test_findings_are_dicts_with_a_code_and_a_message():
    p = good()
    p["regions"] = p["regions"][:1]
    f = _lint(p)
    assert f and all(set(x) >= {"code", "message"} and x["message"] for x in f)


def mut(fn):
    p = copy.deepcopy(good())
    fn(p)
    return p


def drop_step(kind):
    def f(p):
        p["failover"]["steps"] = [s for s in p["failover"]["steps"] if s["kind"] != kind]
    return f


def swap_order(p):
    s = p["failover"]["steps"]
    s[1], s[2] = s[2], s[1]          # promote before fence


def set_(path, value):
    def f(p):
        d = p
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = value
    return f


MUTATIONS = [
    ("one region only", lambda p: p.update(regions=p["regions"][:1]), "regions_too_few"),
    ("two primaries", set_(["regions", 1, "role"], "primary"), "primary_count"),
    ("no health check", set_(["regions", 1, "health_check"], ""), "health_check_missing"),
    ("model pin drift", set_(["regions", 1, "model_pin"], "claude-haiku-5-5"), "model_pin_drift"),
    ("store in unknown region", set_(["stores", 0, "read_regions"], ["region-c"]), "store_region_unknown"),
    ("two writers, no rule", set_(["stores", 0, "write_regions"], ["region-a", "region-b"]), "multi_write_no_conflict_rule"),
    ("lag over RPO", set_(["stores", 2, "rpo_seconds"], 900), "rpo_exceeded"),
    ("sync store with lag", set_(["stores", 1, "rpo_seconds"], 5), "sync_with_lag"),
    ("effects without keys", set_(["idempotency", "effects_use_keys"], False), "effects_not_idempotent"),
    ("dedup store undeclared", set_(["idempotency", "dedup_store"], "nowhere"), "dedup_store_missing"),
    ("async dedup behind async checkpoints", set_(["stores", 1, "replication"], "async"), "dedup_weaker_than_checkpoints"),
    ("no approver", set_(["failover", "approver_role"], ""), "failover_trigger_or_approver"),
    ("too few steps", lambda p: p["failover"].update(steps=p["failover"]["steps"][:3]), "steps_too_few"),
    ("step without rollback", set_(["failover", "steps", 2, "rollback"], ""), "step_incomplete"),
    ("step without duration", set_(["failover", "steps", 2, "duration_minutes"], 0), "step_incomplete"),
    ("unknown step kind", set_(["failover", "steps", 2, "kind"], "hope"), "step_kind_unknown"),
    ("duplicate step id", set_(["failover", "steps", 1, "id"], "F1"), "step_ids_not_unique"),
    ("runbook slower than RTO", set_(["rto_minutes"], 20), "rto_exceeded"),
    ("no fence step", drop_step("fence"), "step_missing_fence"),
    ("no promote step", drop_step("promote"), "step_missing_promote"),
    ("no resume step", drop_step("resume_runs"), "step_missing_resume_runs"),
    ("promote before fence", swap_order, "step_order"),
    ("no regional cap", set_(["regions", 0, "spend_cap_usd_per_day"], 0), "cap_missing"),
    ("caps over global", set_(["global_spend_cap_usd_per_day"], 60), "caps_exceed_global"),
    ("standby cannot carry load", set_(["regions", 1, "spend_cap_usd_per_day"], 10), "standby_cap_below_primary"),
    ("no drill", set_(["drills"], []), "no_drill_evidence"),
    ("drill over RTO marked pass", set_(["drills", 0, "measured_rto_minutes"], 45), "drill_pass_over_rto"),
    ("undated drill", set_(["drills", 0, "date"], "last spring"), "no_drill_evidence"),
    ("store outside residency", set_(["data_residency", 0, "allowed_regions"], ["region-a"]), "residency_violation"),
    ("no residency rule", lambda p: p.update(data_residency=[]), "residency_undeclared"),
    ("shared secrets", set_(["secrets", "per_region_keys"], False), "secrets_shared"),
    ("credential in plan", set_(["secrets", "source"], "api_key = sk-abcdef123456789"), "secret_in_plan"),
]


@pytest.mark.parametrize("name,fn,code", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_each_seeded_defect_is_found(name, fn, code):
    assert code in codes(mut(fn))


@pytest.mark.parametrize("name,fn,code", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_a_defect_does_not_hide_behind_unrelated_findings(name, fn, code):
    # one defect should not flood the report: at most a handful of codes
    assert len(codes(mut(fn))) <= 3


def test_an_active_active_plan_with_a_conflict_rule_is_accepted():
    p = good()
    p["mode"] = "active-active"
    p["regions"][1]["role"] = "primary"
    p["stores"][0]["write_regions"] = ["region-a", "region-b"]
    p["stores"][0]["conflict_resolution"] = "last writer wins by logical clock, replays deduped by idempotency key"
    assert "multi_write_no_conflict_rule" not in codes(p) and "primary_count" not in codes(p)


def test_the_lint_module_cannot_reach_a_network_or_a_cloud():
    src = open(os.path.join(LAB, "plan_lint.py")).read()
    assert not re.search(r"^\s*(import|from)\s+(socket|urllib|http|requests|boto3|botocore|ssl|subprocess|anthropic)\b", src, re.M)


# --- the learner's own plan ---------------------------------------------------------------------

@pytest.fixture(scope="module")
def mine():
    with open(os.path.join(LAB, "deploy_plan.json")) as f:
        return json.load(f)


@pytest.fixture(scope="module")
def doc():
    with open(os.path.join(LAB, "deployment-plan.md")) as f:
        return f.read()


def test_my_plan_lints_clean(mine):
    assert _lint(mine) == []


def test_my_plan_is_not_just_a_copy_of_the_provided_fixture(mine):
    assert mine != good()


def test_the_design_document_has_the_required_sections(doc):
    for h in ("Context", "Failure scenarios", "Topology", "Data and consistency", "Failover runbook", "Cost and caps",
              "Test and drill plan", "Residual risk and owner"):
        assert re.search(r"^#+\s*%s\b" % re.escape(h), doc, re.M | re.I), h


def test_the_document_names_every_region_and_store_in_the_plan(mine, doc):
    for r in mine["regions"]:
        assert r["id"] in doc
    for s in mine["stores"]:
        assert s["name"] in doc


def test_the_document_states_the_rto_rpo_and_says_it_is_design_only(mine, doc):
    assert str(mine["rto_minutes"]) in doc and str(mine["rpo_minutes"]) in doc
    assert re.search(r"design|tabletop|not (been )?run|has not run", doc, re.I)


def test_the_document_names_an_accountable_owner_and_what_was_not_tested(doc):
    assert re.search(r"^\s*Owner\s*:\s*\S+", doc, re.M | re.I) or re.search(r"\bowns\b|\baccountable\b", doc, re.I)
    assert re.search(r"not tested|untested|not claimed|not been tested", doc, re.I)


def test_the_document_has_no_placeholders_or_credentials(doc):
    assert not re.search(r"\bTODO\b|\bTBD\b|\[[A-Za-z ]+\]|lorem|XXX", doc)
    assert not re.search(r"sk-[A-Za-z0-9]{8,}|AKIA[0-9A-Z]{12,}", doc)


# ---- review fixes (R-lanesb-41, 42, 43): defects the linter used to pass -------------------------------
import datetime  # noqa: E402

TODAY = datetime.date(2026, 12, 9)


def redirect_missing(p):
    p["failover"]["steps"] = [s for s in p["failover"]["steps"] if s["kind"] != "redirect"]


def redirect_before_promote(p):
    s = p["failover"]["steps"]
    s[2], s[3] = s[3], s[2]          # F3 promote and F4 redirect trade places


NEW_MUTATIONS = [
    ("no redirect step", redirect_missing, "step_missing_redirect"),
    ("redirect before promote", redirect_before_promote, "step_order"),
    ("standby listed as the writer", set_(["stores", 0, "write_regions"], ["region-b"]), "writer_not_primary"),
    ("replication in capitals", set_(["stores", 0, "replication"], "ASYNC"), "replication_invalid"),
    ("replication missing", lambda p: p["stores"][0].pop("replication"), "replication_invalid"),
    ("checkpoints replication odd and dedup async",
     lambda p: (p["stores"][0].update(replication="eventual"), p["stores"][1].update(replication="async", rpo_seconds=10)),
     "dedup_weaker_than_checkpoints"),
    ("only a failed drill", set_(["drills", 0, "result"], "fail"), "no_drill_evidence"),
    ("impossible drill date", set_(["drills", 0, "date"], "2026-99-99"), "no_drill_evidence"),
    ("drill dated in the future", set_(["drills", 0, "date"], "2031-01-01"), "no_drill_evidence"),
    ("github token", set_(["secrets", "source"], "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2"), "secret_in_plan"),
    ("jwt", set_(["secrets", "source"], "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dBjftJeZ4CVP"), "secret_in_plan"),
    ("credential as a key", lambda p: p["secrets"].update({"sk-abcdef123456789": "x"}), "secret_in_plan"),
    # The reference plan's own miss: detection is part of the RTO. 10 + 26 = 36 against 30.
    ("slow detection pushes the total over the RTO", set_(["failover", "detection_minutes"], 10), "rto_exceeded"),
    ("approval time pushes the total over the RTO", set_(["failover", "approval_minutes"], 5), "rto_exceeded"),
    ("no detection figure", lambda p: p["failover"].pop("detection_minutes"), "detection_missing"),
]


@pytest.mark.parametrize("name,fn,code", NEW_MUTATIONS, ids=[m[0] for m in NEW_MUTATIONS])
def test_each_newly_covered_defect_is_found(name, fn, code):
    assert code in {f["code"] for f in _lint(mut(fn), today=TODAY)}


def test_the_provided_good_plan_still_lints_clean_with_a_fixed_date():
    assert _lint(good(), today=TODAY) == []


def test_the_reference_plans_rto_counts_detection():
    p = good()
    f = p["failover"]
    assert f["detection_minutes"] + sum(s["duration_minutes"] for s in f["steps"]) <= p["rto_minutes"]


@pytest.mark.parametrize("name,change", [
    ("rpo as a string", lambda p: p.update(rpo_minutes="5")),
    ("regions null", lambda p: p.update(regions=None)),
    ("a string among the regions", lambda p: p["regions"].append("region-c")),
    ("stores not a list", lambda p: p.update(stores="none")),
    ("steps a dict", lambda p: p["failover"].update(steps={"F1": 1})),
    ("failover a list", lambda p: p.update(failover=[])),
    ("drills null", lambda p: p.update(drills=None)),
    ("rto a string", lambda p: p.update(rto_minutes="30")),
    ("duration a string", lambda p: p["failover"]["steps"][0].update(duration_minutes="5")),
    ("write regions a string", lambda p: p["stores"][0].update(write_regions="region-a")),
    ("residency not a list", lambda p: p.update(data_residency={"x": 1})),
])
def test_a_malformed_plan_gives_findings_not_an_exception(name, change):
    p = mut(change)
    f = _lint(p, today=TODAY)
    assert f and all(set(x) >= {"code", "message"} for x in f)


def test_a_plan_that_is_not_an_object_gives_a_finding():
    for bad in (None, [], "plan", 5):
        assert [x["code"] for x in _lint(bad)] == ["plan_not_an_object"]


@pytest.mark.parametrize("nan", [float("nan"), float("inf")])
def test_nan_and_infinity_do_not_pass_the_spend_cap_or_other_number_checks(nan):
    assert "cap_missing" in {f["code"] for f in _lint(mut(set_(["regions", 0, "spend_cap_usd_per_day"], nan)), today=TODAY)}
    assert "rto_invalid" in {f["code"] for f in _lint(mut(set_(["rto_minutes"], nan)), today=TODAY)}
    assert "cap_missing" in {f["code"] for f in _lint(mut(set_(["regions", 0, "spend_cap_usd_per_day"], True)), today=TODAY)}


def test_the_global_cap_is_required_when_regions_have_caps():
    assert "caps_exceed_global" in {f["code"] for f in _lint(mut(lambda p: p.pop("global_spend_cap_usd_per_day")), today=TODAY)}


# --- round 2: containers where an id is expected, a typo'd mode, key lookalikes, missing approval, stale drills ----

_BAD_VALUES = [["a"], {"a": 1}]


@pytest.mark.parametrize("bad", _BAD_VALUES, ids=["list", "object"])
@pytest.mark.parametrize("path,code", [
    (["regions", 0, "id"], "region_id_malformed"),
    (["regions", 1, "model_pin"], "model_pin_malformed"),
    (["stores", 0, "name"], "store_name_malformed"),
    (["stores", 0, "data_class"], "data_class_malformed"),
    (["idempotency", "dedup_store"], "dedup_store_malformed"),
], ids=lambda x: x if isinstance(x, str) else None)
def test_a_container_where_an_id_or_name_belongs_is_a_finding_not_a_type_error(path, code, bad):
    found = {f["code"] for f in _lint(mut(set_(path, bad)))}
    assert code in found


def test_a_residency_rule_with_a_container_data_class_is_a_finding_not_a_type_error():
    p = good()
    p["data_residency"][0]["data_class"] = ["x"]
    assert "data_class_malformed" in {f["code"] for f in _lint(p)}


@pytest.mark.parametrize("mode", ["active_passive", "Active-Passive", None, 3, ["active-passive"], ""])
def test_a_mode_that_is_not_one_of_the_two_known_values_is_a_finding(mode):
    p = good()
    p["mode"] = mode
    assert "mode_invalid" in codes_today(p)


def test_a_typo_in_the_mode_cannot_hide_two_primaries():
    p = good()
    p["mode"] = "active_passive"
    p["regions"][1]["role"] = "primary"
    assert "mode_invalid" in codes_today(p)


def test_active_active_with_one_primary_is_a_finding():
    p = good()
    p["mode"] = "active-active"
    assert "primary_count" in codes_today(p)


def codes_today(plan):
    return {f["code"] for f in _lint(plan)}


@pytest.mark.parametrize("text", ["run the risk-assessment checklist", "update task-definitions", "the disk-encryption plan",
                                  "a desk-check of the runbook"])
def test_ordinary_words_that_contain_sk_are_not_credentials(text):
    p = good()
    p["secrets"]["source"] = text
    assert "secret_in_plan" not in codes_today(p)


@pytest.mark.parametrize("text", ["use sk-ant-api03-AbCdEfGhIjKlMnOpQrStUvWxYz0123456789", "key sk-AbCdEfGhIjKlMnOpQr"])
def test_a_claude_or_generic_secret_key_shape_is_flagged(text):
    p = good()
    p["secrets"]["source"] = text
    assert "secret_in_plan" in codes_today(p)


def test_a_missing_approval_time_is_a_finding_when_an_approver_is_named():
    p = good()
    p["failover"].pop("approval_minutes")
    assert "approval_missing" in codes_today(p)
    assert "approval_missing" not in codes_today(good())


def test_a_drill_older_than_a_year_is_not_evidence():
    p = good()
    p["drills"][0]["date"] = "2001-05-01"
    assert "no_drill_evidence" in codes_today(p)
    p["drills"][0]["date"] = "2025-12-08"       # one year and a day before FIXED_TODAY
    assert "no_drill_evidence" in codes_today(p)
    p["drills"][0]["date"] = "2025-12-09"       # exactly 365 days: still counts
    assert "no_drill_evidence" not in codes_today(p)


def test_the_real_clock_is_used_when_no_date_is_given():
    p = good()
    p["drills"][0]["date"] = datetime.date.today().isoformat()
    assert pl.lint(p) == []
