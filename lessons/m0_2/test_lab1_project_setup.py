# Acceptance tests for M0.2 Lab 1. The checker is tested on synthetic projects, then you point it at yours:
#   python project_check.py /path/to/your/project
import json

import pytest
from project_check import check_project


def make(tmp_path, *, md="# Project\nRun tests: pytest -q\n", gitignore=".env\nCLAUDE.local.md\n",
         deny=("Read(./.env)",), rules=None):
    if md is not None:
        (tmp_path / "CLAUDE.md").write_text(md)
    if gitignore is not None:
        (tmp_path / ".gitignore").write_text(gitignore)
    if deny is not None:
        (tmp_path / ".claude").mkdir(exist_ok=True)
        (tmp_path / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"deny": list(deny)}}))
    for name, body in (rules or {}).items():
        (tmp_path / ".claude" / "rules").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".claude" / "rules" / name).write_text(body)
    return tmp_path


def test_good_project_passes(tmp_path):
    assert check_project(make(tmp_path)) == []


def test_missing_claude_md(tmp_path):
    assert any("CLAUDE.md is missing" in p for p in check_project(make(tmp_path, md=None)))


def test_claude_md_over_200_lines(tmp_path):
    md = "pytest\n" + "\n".join(f"rule {i}" for i in range(250))
    assert any("longer than 200" in p for p in check_project(make(tmp_path, md=md)))


def test_exactly_200_lines_is_allowed(tmp_path):
    md = "pytest\n" + "\n".join("x" for _ in range(199))
    assert not any("longer than" in p for p in check_project(make(tmp_path, md=md)))


def test_no_test_command(tmp_path):
    assert any("pytest" in p for p in check_project(make(tmp_path, md="# Project\n")))


@pytest.mark.parametrize("secret", ["key is sk-ant-abcdefghijk1234", "ANTHROPIC_API_KEY=abc123"])
def test_secret_in_claude_md_is_flagged(tmp_path, secret):
    assert any("secret" in p for p in check_project(make(tmp_path, md=f"pytest\n{secret}\n")))


def test_gitignore_must_list_env_and_local_file(tmp_path):
    problems = check_project(make(tmp_path, gitignore="node_modules\n"))
    assert any(".env" in p for p in problems) and any("CLAUDE.local.md" in p for p in problems)


def test_env_read_must_be_denied(tmp_path):
    assert any("Read(./.env)" in p for p in check_project(make(tmp_path, deny=[])))


def test_missing_settings_file(tmp_path):
    assert any("settings.json is missing" in p for p in check_project(make(tmp_path, deny=None)))


def test_rule_without_paths_frontmatter_is_flagged(tmp_path):
    p = make(tmp_path, rules={"api.md": "# API rules\n- validate input\n"})
    assert any("api.md" in x for x in check_project(p))


def test_rule_with_paths_frontmatter_passes(tmp_path):
    body = '---\npaths:\n  - "src/api/**/*.py"\n---\n# API rules\n'
    assert check_project(make(tmp_path, rules={"api.md": body})) == []


def test_paths_line_in_the_body_does_not_count_as_frontmatter(tmp_path):
    # R-M01-03: the frontmatter test must look only between the first two --- lines.
    body = "---\ndescription: x\n---\nbody\npaths: none here\n"
    assert any("api.md" in x for x in check_project(make(tmp_path, rules={"api.md": body})))


def test_settings_that_is_not_a_json_object_is_a_problem_not_a_crash(tmp_path):
    p = make(tmp_path, deny=None)
    (p / ".claude").mkdir(exist_ok=True)
    (p / ".claude" / "settings.json").write_text("[]")
    assert any("JSON object" in x for x in check_project(p))
