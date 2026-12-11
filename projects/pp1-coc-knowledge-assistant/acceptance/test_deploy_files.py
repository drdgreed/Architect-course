"""Static checks on the deploy files. Docker is never run here; these catch the common mistakes by reading the files."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def read(name):
    p = ROOT / name
    if not p.exists():
        pytest.fail("%s is missing" % name)
    return p.read_text()


def test_dockerfile_pins_the_base_image_and_drops_root():
    text = read("Dockerfile")
    froms = re.findall(r"(?mi)^FROM\s+(\S+)", text)
    assert froms and all(":" in f and not f.endswith(":latest") for f in froms if f.lower() != "scratch")
    users = re.findall(r"(?mi)^USER\s+(\S+)", text)
    assert users and users[-1] not in ("root", "0")
    assert re.search(r"(?mi)^HEALTHCHECK\b", text)


def test_no_secret_is_baked_into_any_deploy_file():
    key_like = re.compile(r"sk-[A-Za-z0-9_-]{10,}")
    for name in ("Dockerfile", "compose.yaml", ".env.example", ".dockerignore"):
        text = read(name)
        assert not key_like.search(text), name
    assert not re.search(r"(?mi)^(ENV|ARG)\s+ANTHROPIC_API_KEY", read("Dockerfile"))
    assert not re.search(r"(?m)ANTHROPIC_API_KEY[ \t]*[:=][ \t]*\S+", read("compose.yaml"))


def test_dockerignore_keeps_secrets_and_the_answer_key_out_of_the_image():
    lines = {l.strip() for l in read(".dockerignore").splitlines()}
    assert ".env" in lines and ".git" in lines


def test_compose_reads_the_key_from_the_environment_and_sets_caps():
    compose = read("compose.yaml")
    assert "ANTHROPIC_API_KEY" in compose and "SPEND_CAP_USD" in compose and "MAX_MODEL_CALLS_PER_QUESTION" in compose
    assert "healthcheck" in compose


def test_env_example_lists_the_caps_with_placeholder_values():
    text = read(".env.example")
    for name in ("ANTHROPIC_API_KEY", "SPEND_CAP_USD", "MAX_MODEL_CALLS_PER_QUESTION", "CLAUDE_MODEL"):
        assert re.search(r"(?m)^#?\s*%s=" % name, text), name


def test_defaults_build_the_learner_copy_and_reference_is_opt_in():
    # A learner's copy has no reference/ folder, so no default may point at it.
    assert re.search(r"(?m)^ARG\s+APP_DIR=\.\s*$", read("Dockerfile"))
    assert "APP_DIR:-.}" in read("compose.yaml")
    assert re.search(r"(?m)^LAB\s*\?=\s*\.\s*$", read("Makefile"))
    assert "docker compose up --build" in read("CLAUDE.md.template")
    assert "APP_DIR=reference" not in read("CLAUDE.md.template")


def test_compose_passes_dotenv_into_the_container_without_a_secret():
    compose = read("compose.yaml")
    assert re.search(r"(?m)^\s*env_file:\s*$", compose) and re.search(r"(?m)^\s*-\s*path:\s*\.env\s*$", compose)
    assert re.search(r"(?m)^\s*required:\s*false\s*$", compose)
    assert not re.search(r"(?m)^\s*restart:\s*unless-stopped", compose)  # a restart would reset the per-process spend cap


def test_compose_is_hardened():
    compose = read("compose.yaml")
    assert re.search(r"(?m)^\s*read_only:\s*true", compose)
    assert re.search(r"(?m)^\s*cap_drop:\s*\n\s*-\s*ALL", compose)
    assert "no-new-privileges:true" in compose
    assert re.search(r'"127\.0\.0\.1:', compose)


def test_review_log_is_the_learners_and_adr_is_a_draft():
    settings = read(".claude/settings.json.template")
    assert '"Edit(review-log.md)"' in settings
    deny = settings.split('"deny"')[1]
    assert '"Edit(review-log.md)"' in deny and '"Edit(adr.md)"' not in settings.split('"deny"')[1]
    assert '"Edit(adr.md)"' in settings.split('"ask"')[0]
    for name in ("README.md", "CLAUDE.md.template"):
        text = read(name)
        assert "review-log.md" in text and "adr.md" in text, name


def test_spec_names_min_score_and_refusal_gate():
    spec = read("SPEC.md")
    for token in ("min_score", "MIN_SCORE", "refusal_gate", "REFUSAL_GATE"):
        assert token in spec, token


# --- review fixes: settings template, compose and build context -----------------------------------------------------

def _settings():
    import json
    return json.loads(read(".claude/settings.json.template"))


def test_settings_template_has_no_bare_tool_in_allow_and_starts_in_plan_mode():
    cfg = _settings()
    allow = cfg["permissions"]["allow"]
    assert "Read" not in allow and "Edit" not in allow and all("(" in rule for rule in allow if rule.startswith(("Read", "Edit")))
    assert cfg["permissions"]["defaultMode"] == "plan"            # the README and CLAUDE.md say: plan first


def test_a_build_or_test_recipe_cannot_be_edited_and_run_without_a_prompt():
    perms = _settings()["permissions"]
    for target in ("Edit(Makefile)", "Edit(Dockerfile)", "Edit(compose.yaml)", "Edit(.dockerignore)"):
        assert target not in perms["allow"] and target in perms["ask"], target
    assert "Bash(make *)" in perms["ask"] and not any(r.startswith("Bash(make") for r in perms["allow"])


def test_secret_files_are_denied_by_name_and_env_example_stays_readable():
    deny = _settings()["permissions"]["deny"]
    for rule in ("Read(**/.env)", "Read(**/.env.local)", "Read(**/.env.production)", "Read(**/*.pem)", "Read(~/.ssh/**)", "WebFetch"):
        assert rule in deny, rule
    assert not any(".env.example" in r for r in deny)


def test_the_sandbox_is_on_and_cannot_silently_fall_back():
    sandbox = _settings()["sandbox"]
    assert sandbox == {"enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": False}


def test_the_deny_list_does_not_claim_protection_it_lacks():
    deny = _settings()["permissions"]["deny"]
    assert "Bash(docker run --privileged *)" not in deny           # matched only when it was the first argument
    assert "guardrail" in read("CLAUDE.md.template") and "sandbox" in read("CLAUDE.md.template").lower()


def test_compose_does_not_blank_the_keys_that_env_file_supplies():
    compose = read("compose.yaml")
    assert not re.search(r"(?m)^\s+(ANTHROPIC_API_KEY|SERVICE_API_KEY):\s*$", compose)
    assert "ANTHROPIC_API_KEY" in compose                           # named in the comment that explains where it comes from


def test_compose_bounds_cpu_logs_and_the_tmpfs_and_reaps_children():
    compose = read("compose.yaml")
    assert re.search(r'(?m)^\s*cpus:\s*"?1', compose) and re.search(r"(?m)^\s*init:\s*true", compose)
    assert "max-size" in compose and re.search(r"/app/\.index:[^\n]*size=\d+m", compose)


def test_the_application_code_is_not_writable_by_the_runtime_user():
    text = read("Dockerfile")
    assert not re.search(r"chown\s+-R\s+\S+\s+/app\s*$", text, re.M)
    assert re.search(r"chown\s+coc:coc\s+/app/\.index", text)


def test_ignore_files_match_nested_secrets_and_bytecode():
    di = {l.strip() for l in read(".dockerignore").splitlines()}
    assert {"**/.env", "**/.env.*", "!**/.env.example", "**/*.pem", "**/*.key", "**/__pycache__", "**/*.pyc"} <= di
    gi = {l.strip() for l in read(".gitignore").splitlines()}
    assert {".env", ".env.*", "!.env.example"} <= gi


def test_env_example_floors_are_the_calibrated_defaults():
    from coc_assistant.config import Settings
    text = read(".env.example")
    s = Settings()
    assert re.search(r"(?m)^MIN_RELEVANCE=%s\s*$" % re.escape(("%.2f" % s.min_relevance)), text)
    assert re.search(r"(?m)^MIN_SCORE=%s\s*$" % re.escape(("%.2f" % s.min_score)), text)
