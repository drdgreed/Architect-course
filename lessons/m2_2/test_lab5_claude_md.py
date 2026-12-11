"""Lab 5 acceptance tests: a project CLAUDE.md that follows the Claude Code memory guidance (offline).

Checks the file in LAB_DIR. It cannot judge whether the rules are good; that is the graded review.
"""
import os
import re

import pytest

PATH = os.path.join(os.environ.get("LAB_DIR", "."), "CLAUDE.md")
pytestmark = pytest.mark.skipif(not os.path.exists(PATH), reason="CLAUDE.md not found in LAB_DIR")


@pytest.fixture(scope="module")
def text():
    return open(PATH, encoding="utf-8").read()


def test_under_200_lines(text):
    assert len(text.splitlines()) < 200, "Anthropic guidance: target under 200 lines per CLAUDE.md"


def test_has_the_exact_test_command(text):
    assert re.search(r"`[^`]*pytest[^`]*`", text)


def test_has_a_compaction_section_that_names_what_to_preserve(text):
    m = re.search(r"^#+\s*.*(summary|compact).*$", text, re.I | re.M)
    assert m, "add a heading such as 'Summary instructions'"
    after = text[m.end():].lower()
    assert "preserve" in after or "keep" in after
    assert any(w in after for w in ("file path", "test", "decision"))


def test_rules_are_specific_not_vague(text):
    vague = re.compile(r"\b(write clean code|be careful|follow best practices|high quality)\b", re.I)
    assert not vague.search(text)


def test_no_credentials_or_placeholders(text):
    assert not re.search(r"sk-ant-[A-Za-z0-9_\-]{10,}|AKIA[0-9A-Z]{12,}|api[_-]?key\s*[:=]\s*\S{12,}", text, re.I)
    assert not re.search(r"TODO|TBD|\[[A-Z ]{3,}\]|lorem ipsum", text)


def test_imports_resolve_to_real_files(text):
    base = os.path.dirname(PATH)
    for imp in re.findall(r"(?m)^\s*@([\w./\-]+)", text):
        assert os.path.exists(os.path.join(base, imp)), f"@{imp} does not exist"


def test_states_how_to_approach_edits(text):
    assert re.search(r"plan mode|plan first", text, re.I)
