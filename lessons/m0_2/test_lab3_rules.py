# Acceptance tests for M0.2 Lab 3: a teaching model of the permission rule order.
import pytest
from rules_eval import decide

RULES = {
    "deny": ["Bash(git push *)", "Read(./.env)", "Read(./secrets/**)"],
    "ask": ["Bash(git commit *)"],
    "allow": ["Bash(npm run *)", "Bash(git status)", "Read(./src/**)", "Bash(pytest *)"],
}


def test_deny_wins():
    assert decide(RULES, "Bash", "git push origin main") == "deny"


def test_ask_rule_prompts():
    assert decide(RULES, "Bash", "git commit -m x") == "ask"


def test_allow_rule_runs_without_asking():
    assert decide(RULES, "Bash", "npm run build") == "allow"


def test_exact_allow_rule_does_not_match_a_longer_command():
    assert decide(RULES, "Bash", "git status --short") == "ask"


def test_trailing_star_also_matches_the_bare_command():
    assert decide({"allow": ["Bash(pytest *)"]}, "Bash", "pytest") == "allow"


def test_unmatched_call_falls_back_to_default():
    assert decide(RULES, "Bash", "curl https://example.com") == "ask"
    assert decide(RULES, "Bash", "curl https://example.com", default="deny") == "deny"


def test_an_allow_cannot_carve_an_exception_out_of_a_deny():
    rules = {"deny": ["Bash(aws *)"], "allow": ["Bash(aws s3 ls)"]}
    assert decide(rules, "Bash", "aws s3 ls") == "deny"


def test_an_ask_beats_a_more_specific_allow():
    rules = {"ask": ["Bash(git *)"], "allow": ["Bash(git status)"]}
    assert decide(rules, "Bash", "git status") == "ask"


def test_read_rules_use_path_globs():
    assert decide(RULES, "Read", "./.env") == "deny"
    assert decide(RULES, "Read", "./secrets/db/password.txt") == "deny"
    assert decide(RULES, "Read", "./src/app/main.py") == "allow"


def test_compound_command_denied_if_any_part_is_denied():
    assert decide(RULES, "Bash", "git status && git push origin main") == "deny"


def test_compound_command_needs_every_part_allowed():
    assert decide(RULES, "Bash", "npm run build && rm -rf build") == "ask"
    assert decide(RULES, "Bash", "npm run build && npm run test") == "allow"


def test_bad_rule_text_is_rejected():
    with pytest.raises(ValueError):
        decide({"deny": ["not a rule!!"]}, "Bash", "ls")


def test_git_global_options_and_wrappers_do_not_hide_a_denied_command():
    """R2 fix wave (P3). This replaces a test that asserted `git -C . push` was allowed. The real matcher has that
    gap and the docs say so, but a teaching model should fail closed. A deny rule on a command string is still
    only a speed bump (defence in depth); the OS sandbox is the boundary."""
    rules = {"deny": ["Bash(git push *)"], "allow": ["Bash(git *)"]}
    assert decide(rules, "Bash", "git push origin main") == "deny"
    for cmd in ("git -C . push origin main", "git --no-pager push", "git -c core.pager=cat push", "sudo git push",
                "env A=1 git push", "timeout 5 git push", "nohup git push", "bash -c 'git push origin'",
                "bash -lc \"git push origin\"", "{ git push; }", "( git push )", "for i in 1; do git push; done",
                "git \\\n push origin"):
        assert decide(rules, "Bash", cmd) == "deny", cmd
    assert decide(rules, "Bash", "git status") == "allow"
    assert decide(rules, "Bash", "git -C . status") == "ask"  # rewritten commands are never auto-allowed


def test_abbreviated_dangerous_flags_are_expanded():
    big = "--for" + "ce"
    rules = {"deny": ["Bash(git push %s *)" % big, "Bash(git push --force-with-lease *)", "Bash(git reset --hard *)"], "allow": ["Bash(git *)"]}
    for cmd in ("git push %s origin" % big, "git push --for origin", "git push --force-with-lea origin",
                "git reset --ha HEAD~1", "git -C x reset --har HEAD~1"):
        assert decide(rules, "Bash", cmd) == "deny", cmd


def test_empty_unparsable_or_overlong_commands_are_denied():
    rules = {"allow": ["Bash(echo *)"]}
    for cmd in ("", "   ", "echo 'unbalanced", "echo " + "x" * 10_001):
        assert decide(rules, "Bash", cmd, default="allow") == "deny", cmd[:20]
    # A quoted ";" is data, not a reason to deny. The old assertion ("ask") locked in a splitter that cut the
    # quote in half; a correct parser gives "allow", a cautious one "ask". Only "deny" is wrong here. The
    # instructor suite (test_shared_filter_table.py) asserts "allow" against the shared filter.
    assert decide(rules, "Bash", "echo 'a; b'") in ("allow", "ask")


def test_command_substitution_is_matched_and_never_auto_allowed():
    # R-M01-02: the first thing a learner tries is hiding a denied command inside $(...) or backticks.
    rules = {"deny": ["Bash(git push *)"], "allow": ["Bash(pytest *)"]}
    assert decide(rules, "Bash", "pytest $(git push origin main)") == "deny"
    assert decide(rules, "Bash", "pytest `git push origin main`") == "deny"
    assert decide(rules, "Bash", "pytest $(date)") == "ask"  # unknown inner command: fail closed


def test_lone_ampersand_and_newline_split_commands():
    rules = {"deny": ["Bash(git push *)"], "allow": ["Bash(pytest *)"]}
    assert decide(rules, "Bash", "pytest & git push origin main") == "deny"
    assert decide(rules, "Bash", "pytest\ngit push origin main") == "deny"


def test_dot_slash_does_not_hide_a_denied_path():
    assert decide({"deny": ["Read(./.env)"]}, "Read", ".env") == "deny"
    assert decide({"deny": ["Read(.env)"]}, "Read", "./.env") == "deny"


def test_double_star_slash_matches_zero_or_more_directories():  # R2-lessons-m0-m1-04
    rules = {"deny": ["Read(**/.env)"]}
    for path in (".env", "./.env", "a/.env", "a/b/.env"):
        assert decide(rules, "Read", path) == "deny", path
    assert decide(rules, "Read", ".env.example") == "ask"
    assert decide(rules, "Read", "src/main.py") == "ask"
