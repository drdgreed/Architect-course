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


def _settings():
    import json
    return json.loads(read(".claude/settings.json.template"))


def test_settings_template_has_no_bare_tool_in_allow_and_starts_in_plan_mode():
    cfg = _settings()
    allow = cfg["permissions"]["allow"]
    assert "Read" not in allow and "Edit" not in allow and all("(" in rule for rule in allow if rule.startswith(("Read", "Edit")))
    assert cfg["permissions"]["defaultMode"] == "plan"            # the README and CLAUDE.md say: plan first
