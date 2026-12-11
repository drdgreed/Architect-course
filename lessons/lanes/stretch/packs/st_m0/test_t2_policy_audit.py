# ST-0.2 acceptance tests: permission-policy audit. Offline, pure functions.
import pytest
from policy_audit import audit_settings

GOOD = {"permissions": {"allow": ["Bash(pytest *)", "Bash(git status)"], "ask": ["Bash(pip install *)"],
                        "deny": ["Read(./.env)", "Bash(git push *)"], "defaultMode": "acceptEdits"}}


def codes(settings, **kw):
    return [f["code"] for f in audit_settings(settings, **kw)]


def with_perms(**kw):
    base = {"allow": [], "deny": ["Read(./.env)"]}
    base.update(kw)
    return {"permissions": base}


def test_a_clean_policy_has_no_findings():
    assert audit_settings(GOOD) == []


def test_empty_settings_only_miss_the_secret_deny():
    assert codes({}) == ["SECRET_NOT_DENIED"]
    assert codes({"permissions": None}) == ["SECRET_NOT_DENIED"]


@pytest.mark.parametrize("rule", ["Bash", "Bash(*)", "Edit", "Write(*)", "Bash(:*)"])
def test_broad_allow_rules_are_flagged(rule):
    f = audit_settings(with_perms(allow=[rule]))
    assert [x["code"] for x in f] == ["BROAD_ALLOW"] and f[0]["rule"] == rule


@pytest.mark.parametrize("rule", ["Bash(pytest *)", "Edit(src/**)", "Read(./docs/**)"])
def test_narrow_allow_rules_are_fine(rule):
    assert audit_settings(with_perms(allow=[rule])) == []


def test_allow_covered_by_a_deny_prefix_is_dead():
    f = audit_settings(with_perms(allow=["Bash(git push origin main)"], deny=["Read(./.env)", "Bash(git push *)"]))
    assert [x["code"] for x in f] == ["ALLOW_SHADOWED"]
    assert "Bash(git push *)" in f[0]["message"]


def test_identical_allow_and_deny_is_dead():
    assert "ALLOW_SHADOWED" in codes(with_perms(allow=["Read(./secrets/**)"], deny=["Read(./.env)", "Read(./secrets/**)"]))


def test_a_deny_only_shadows_its_own_tool_and_its_own_prefix():
    assert audit_settings(with_perms(allow=["Bash(git status)"], deny=["Read(./.env)", "Bash(git push *)"])) == []
    assert audit_settings(with_perms(allow=["Edit(git push)"], deny=["Read(./.env)", "Bash(git push *)"])) == []
    assert audit_settings(with_perms(allow=["Bash(git pushd *)"], deny=["Read(./.env)", "Bash(git push *)"])) == []


def test_missing_env_deny_is_flagged_and_any_env_path_counts():
    assert codes(with_perms(deny=["Bash(rm *)"])) == ["SECRET_NOT_DENIED"]
    assert codes(with_perms(deny=["Read(./config/.env.local)"])) == []
    assert codes(with_perms(deny=["Edit(./.env)"])) == ["SECRET_NOT_DENIED"]  # a write deny does not stop reads


def test_bypass_mode_needs_a_declared_boundary():
    s = with_perms(defaultMode="bypassPermissions")
    assert codes(s) == ["BYPASS_MODE"]
    assert codes(s, isolated=True) == []


def test_unknown_mode_is_flagged_and_all_six_documented_modes_pass():
    assert codes(with_perms(defaultMode="yolo")) == ["UNKNOWN_MODE"]
    for m in ("default", "acceptEdits", "plan", "auto", "dontAsk", "bypassPermissions"):
        assert codes(with_perms(defaultMode=m), isolated=True) == []


def test_findings_are_sorted_and_carry_a_message():
    s = {"permissions": {"allow": ["Write", "Bash"], "deny": [], "defaultMode": "bypassPermissions"}}
    f = audit_settings(s)
    assert [(x["code"], x["rule"]) for x in f] == [("BROAD_ALLOW", "Bash"), ("BROAD_ALLOW", "Write"),
                                                   ("BYPASS_MODE", "defaultMode"), ("SECRET_NOT_DENIED", "")]
    assert all(x["message"] for x in f)


# R-LA-12, R-LA-36
@pytest.mark.parametrize("rule", ["Edit(**)", "Write(**/*)", "Read(**)", "Edit(./**)", "Write(/**)"])
def test_match_everything_path_patterns_are_broad_allows(rule):
    assert codes(with_perms(allow=[rule])) == ["BROAD_ALLOW"]


@pytest.mark.parametrize("deny", ["Bash", "Bash(:*)", "Bash(*)"])
def test_a_deny_for_the_whole_tool_shadows_every_allow_of_that_tool(deny):
    assert "ALLOW_SHADOWED" in codes(with_perms(allow=["Bash(git status)"], deny=["Read(./.env)", deny]))


@pytest.mark.parametrize("bad", [5, None, ["Bash"], "   "])
def test_a_rule_that_is_not_a_readable_string_is_reported_not_a_crash(bad):
    assert "INVALID_RULE" in codes(with_perms(allow=[bad]))


def test_the_secret_message_does_not_claim_a_read_deny_stops_shell_cat():
    msg = [f for f in audit_settings({}) if f["code"] == "SECRET_NOT_DENIED"][0]["message"]
    assert "shell" in msg


def _codes(settings):
    return [f["code"] for f in audit_settings(settings)]


# R2-lanes-a-10: the audit agrees with the settings it reads, and reports a bad shape instead of crashing.
@pytest.mark.parametrize("deny", [["Read"], ["Read(**)"], ["Read(./.env)"], ["Read(**/.env*)"]])
def test_a_read_deny_that_covers_env_clears_the_secret_finding(deny):
    assert "SECRET_NOT_DENIED" not in _codes({"permissions": {"deny": deny}})


def test_a_look_alike_file_name_does_not_count_as_denying_env():
    assert "SECRET_NOT_DENIED" in _codes({"permissions": {"deny": ["Read(./.environment-notes.md)"]}})


def test_a_bare_websearch_allow_gets_advice_that_fits_a_tool_with_no_pattern():
    f = [x for x in audit_settings({"permissions": {"allow": ["WebSearch"]}}) if x["code"] == "BROAD_ALLOW"]
    assert f and "no pattern" in f[0]["message"] and "name the commands" not in f[0]["message"]


@pytest.mark.parametrize("settings", [["x"], "text", 5, {"permissions": ["a"]}, {"permissions": {"allow": "Bash"}},
                                      {"permissions": {"deny": {"a": 1}}}])
def test_a_wrongly_shaped_settings_object_is_reported_not_raised(settings):
    assert "INVALID_RULE" in _codes(settings)


@pytest.mark.parametrize("rule", ["mcp__github__*", "mcp__github", "mcp__*"])
def test_an_mcp_server_wildcard_is_a_valid_rule_shape(rule):
    # The permissions page documents mcp__server and mcp__server__* as whole-server rules, and mcp__* as a deny glob.
    assert "INVALID_RULE" not in codes(with_perms(allow=[rule]))
    assert "INVALID_RULE" not in codes(with_perms(deny=["Read(./.env)", rule]))
