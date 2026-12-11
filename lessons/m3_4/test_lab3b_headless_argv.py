# Acceptance tests for M3.4 Lab 3 (part B): the -p caveat. Builds argument lists only; nothing is executed.
import pytest

from headless import build_headless_argv

KW = dict(allowed_tools=["Read", "Bash(npm test *)"], max_turns=8, max_budget_usd=0.5)


def test_untrusted_repo_gets_bare_mode_and_a_trusted_one_does_not():
    assert "--bare" in build_headless_argv("review", repo_trusted=False, **KW)
    assert "--bare" not in build_headless_argv("review", repo_trusted=True, **KW)


def test_every_run_has_caps_and_a_non_bypass_permission_mode():
    argv = build_headless_argv("review", repo_trusted=False, **KW)
    assert argv[argv.index("--max-turns") + 1] == "8"
    assert argv[argv.index("--max-budget-usd") + 1] == "0.50"
    assert argv[argv.index("--permission-mode") + 1] == "dontAsk"
    assert argv[0] == "claude" and "-p" in argv


def test_the_prompt_is_one_argument_never_a_shell_string():
    nasty = "review; rm -rf / && echo $(whoami)"
    argv = build_headless_argv(nasty, repo_trusted=False, **KW)
    assert argv[argv.index("-p") + 1] == nasty


@pytest.mark.parametrize("bad", [
    dict(permission_mode="bypassPermissions"),
    dict(allowed_tools=[]),
    dict(allowed_tools=["Bash"]),
    dict(max_turns=0),
    dict(max_budget_usd=0),
])
def test_unsafe_or_uncapped_requests_are_refused(bad):
    with pytest.raises(ValueError):
        build_headless_argv("review", repo_trusted=True, **dict(KW, **bad))
