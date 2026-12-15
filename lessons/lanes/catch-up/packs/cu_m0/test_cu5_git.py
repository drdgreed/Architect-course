# Acceptance tests for CU-0.5: reading `git status --porcelain` and choosing safe commands. Offline, no git needed.
import pytest
from git_basics import is_risky, parse_porcelain, undo_command

STATUS = """ M src/app.py
M  src/new.py
MM src/both.py
A  docs/a.md
?? notes.txt
R  old_name.py -> new_name.py
UU src/clash.py
"""


def test_unstaged_edit_is_modified():
    assert "src/app.py" in parse_porcelain(STATUS)["modified"]
    assert "src/app.py" not in parse_porcelain(STATUS)["staged"]


def test_staged_only_file():
    r = parse_porcelain(STATUS)
    assert "src/new.py" in r["staged"] and "src/new.py" not in r["modified"]


def test_file_staged_and_modified_appears_in_both():
    r = parse_porcelain(STATUS)
    assert "src/both.py" in r["staged"] and "src/both.py" in r["modified"]


def test_added_file_is_staged():
    assert "docs/a.md" in parse_porcelain(STATUS)["staged"]


def test_untracked():
    assert parse_porcelain(STATUS)["untracked"] == ["notes.txt"]


def test_rename_counts_under_the_new_path():
    r = parse_porcelain(STATUS)
    assert "new_name.py" in r["staged"] and "old_name.py" not in r["staged"]


def test_conflict_is_reported_once_and_only_as_conflict():
    r = parse_porcelain(STATUS)
    assert r["conflicted"] == ["src/clash.py"]
    assert "src/clash.py" not in r["staged"] + r["modified"]


def test_clean_tree_gives_empty_lists():
    assert parse_porcelain("") == {"staged": [], "modified": [], "untracked": [], "conflicted": []}


def test_undo_unstage_keeps_the_edit():
    assert undo_command("unstage", "a.py") == "git restore --staged -- a.py"


def test_undo_edit_sets_it_aside_instead_of_discarding():
    assert undo_command("edit", "a.py") == "git stash push -- a.py"


def test_undo_commit_adds_a_revert_instead_of_rewriting_history():
    assert undo_command("commit") == "git revert --no-edit HEAD"


def test_untracked_is_a_dry_run_only():
    assert undo_command("untracked", "tmp dir") == "git clean -n -- 'tmp dir'"


@pytest.mark.parametrize("kind", ["unstage", "edit", "commit", "untracked"])
def test_no_advice_is_ever_destructive(kind):
    cmd = undo_command(kind, "x.py")
    assert not is_risky(cmd)
    for bad in ("reset --hard", "--force", " -f", "checkout --", "restore ."):
        assert bad not in cmd


def test_path_with_shell_characters_is_quoted():
    assert "'a; rm -rf x'" in undo_command("edit", "a; rm -rf x")


def test_unknown_kind_and_missing_path_raise():
    with pytest.raises(ValueError):
        undo_command("explode", "x")
    with pytest.raises(ValueError):
        undo_command("edit")


@pytest.mark.parametrize("cmd", [
    "git reset --hard HEAD~1", "git clean -fd", "git clean -f", "git push --force", "git push -f origin main",
    "git push --force-with-lease", "git branch -D old", "git checkout -- .", "git restore .",
    "git commit --no-verify -m x", "git commit -n -m x", "rm -rf build", "rm -r build", "git -C . push --force",
])
def test_risky_commands_are_flagged(cmd):
    assert is_risky(cmd) is True


@pytest.mark.parametrize("cmd", [
    "git status", "git diff", "git log --oneline", "git switch -c fix/login", "git add src/app.py",
    "git commit -m 'fix login'", "git clean -n", "git clean -nd", "git restore --staged a.py",
    "git stash push -- a.py", "git revert --no-edit HEAD", "git push origin fix/login", "rm notes.txt", "ls -la",
])
def test_ordinary_commands_are_not_flagged(cmd):
    assert is_risky(cmd) is False


def test_unparseable_command_is_treated_as_risky():
    assert is_risky("git commit -m 'unterminated") is True


# R-LA-01: the first version looked only at the first word and only at `restore .`. Each of these slipped through.




@pytest.mark.parametrize("cmd", ["", "   ", "\n", "x" * 5000])
def test_empty_or_oversized_command_fails_closed(cmd):
    assert is_risky(cmd) is True




# R-LA-32: quoted paths and ignored files.


# R2-lanes-a-01 to -03: compound commands, a # inside a word, env -S, option abbreviations, continuations.




def test_a_non_string_command_fails_closed():
    assert is_risky(None) is True


# R2-lanes-a-21: an arrow inside a quoted path, and octal escapes for non-ASCII names.
