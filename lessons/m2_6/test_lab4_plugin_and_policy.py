# lessons/m2_6/test_lab4_plugin_and_policy.py: learners run these, they do not write them.
# PLUGIN_DIR=path/to/your-plugin  MANAGED_SETTINGS=path/to/managed-settings.example.json  pytest -q --tb=short
import os

import pytest

from extension_point import choose_extension_point
from plugin_lint import lint_managed_settings, lint_plugin

PLUGIN_DIR = os.environ.get("PLUGIN_DIR", "coc-plugin")
MANAGED = os.environ.get("MANAGED_SETTINGS", "managed-settings.example.json")


def need(**kw):
    base = dict(org_must_enforce=False, must_always_run=False, needs_external_system=False,
                needs_isolation_or_tool_limit=False, is_procedure=False, is_fact_or_convention=False,
                distribute_to_many=False)
    base.update(kw)
    return base


# --- FA-2.6 in executable form: place each requirement ----------------------------------

@pytest.mark.parametrize("kw,expected", [
    (dict(is_fact_or_convention=True), "claude_md"),                      # "refunds are in USD, order ids look like ORD-123"
    (dict(is_procedure=True), "skill"),                                   # "how we triage a refund"
    (dict(needs_isolation_or_tool_limit=True), "subagent"),               # "read-only reviewer with its own context"
    (dict(must_always_run=True), "hook"),                                 # "never run a destructive command"
    (dict(needs_external_system=True), "mcp"),                            # "read tickets from the ticket system"
    (dict(org_must_enforce=True, must_always_run=True), "managed_settings"),
])
def test_each_requirement_lands_in_one_place(kw, expected):
    assert choose_extension_point(need(**kw))["primary"] == expected


def test_distribution_adds_a_plugin_wrapper_not_a_new_primary():
    out = choose_extension_point(need(is_procedure=True, distribute_to_many=True))
    assert out == {"primary": "skill", "package_as_plugin": True}


def test_an_undescribed_need_is_rejected():
    with pytest.raises(ValueError):
        choose_extension_point(need())


# --- the checker on a broken plugin ------------------------------------------------------

def test_checker_catches_components_inside_dot_claude_plugin(tmp_path):
    root = tmp_path / "p"
    (root / ".claude-plugin" / "skills").mkdir(parents=True)
    (root / ".claude-plugin" / "plugin.json").write_text('{"name": "p"}')
    problems = lint_plugin(str(root))
    assert any("only plugin.json belongs" in x for x in problems)


# --- the learner's artifacts -------------------------------------------------------------

def test_my_plugin_passes_the_checker():
    if not os.path.isdir(PLUGIN_DIR):
        pytest.fail("no plugin directory at %s" % PLUGIN_DIR)
    assert lint_plugin(PLUGIN_DIR) == []


def test_my_managed_settings_example_passes():
    if not os.path.exists(MANAGED):
        pytest.fail("no managed settings example at %s" % MANAGED)
    assert lint_managed_settings(open(MANAGED, encoding="utf-8").read()) == []
