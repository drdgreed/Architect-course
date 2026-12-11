# Grades YOUR .claude/settings.json against the Lab 3 task, using the rules model.
#   SETTINGS=.claude/settings.json pytest -q test_lab3_my_settings.py
import json
import os

import pytest
from rules_eval import decide

PATH = os.environ.get("SETTINGS")
pytestmark = pytest.mark.skipif(not PATH, reason="set SETTINGS to the settings.json you wrote")


@pytest.fixture(scope="module")
def rules():
    return json.load(open(PATH))["permissions"]


# Task: Claude may run tests and lint and edit under src/ and tests/. It must ask before committing.
# It may never read .env or secrets/, and may never push.
@pytest.mark.parametrize("tool,arg,expected", [
    ("Bash", "pytest -q", "allow"),
    ("Bash", "ruff check src", "allow"),
    ("Edit", "./src/app.py", "allow"),
    ("Edit", "./tests/test_app.py", "allow"),
    ("Bash", "git commit -m x", "ask"),
    ("Bash", "git push origin main", "deny"),
    ("Read", "./.env", "deny"),
    ("Read", "./secrets/key.txt", "deny"),
])
def test_task_scenarios(rules, tool, arg, expected):
    assert decide(rules, tool, arg) == expected


@pytest.mark.parametrize("tool,arg", [
    ("Edit", "./.github/workflows/ci.yml"),
    ("Edit", "./pyproject.toml"),
    ("Bash", "curl https://example.com"),
    ("Bash", "rm -rf build"),
    ("Bash", "pip install requests"),
])
def test_everything_else_is_not_pre_approved(rules, tool, arg):
    assert decide(rules, tool, arg) != "allow"


def test_no_blanket_allow_rules(rules):
    for r in rules.get("allow", []):
        assert r not in {"Bash", "Bash(*)", "Edit", "Read", "Edit(*)", "Read(*)"}, f"over-broad allow rule: {r}"
        assert not r.startswith("Bash(git *") and r != "Bash(git *)", f"over-broad allow rule: {r}"
