"""R8: the container files. Read as text, because no test here may run docker or touch a network."""
import os
import re

import pytest


def read(lab_dir, name):
    path = os.path.join(lab_dir, name)
    assert os.path.exists(path), "%s is missing" % name
    with open(path, encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture
def dockerfile(lab_dir):
    return read(lab_dir, "Dockerfile")


@pytest.fixture
def compose(lab_dir):
    return read(lab_dir, "compose.yaml")


def test_base_image_is_pinned_to_a_specific_tag(dockerfile):
    froms = re.findall(r"(?mi)^FROM\s+(\S+)", dockerfile)
    assert froms
    for image in froms:
        assert ":" in image and not image.endswith(":latest"), "pin the base image tag: %s" % image
        assert re.search(r":\d+\.\d+", image), "tag should carry at least major.minor: %s" % image


def test_container_runs_as_a_non_root_user(dockerfile):
    users = re.findall(r"(?mi)^USER\s+(\S+)", dockerfile)
    assert users, "no USER line"
    for part in users[-1].split(":"):  # user and group alike
        assert part not in ("root", "0"), "the last USER must not be root: %s" % users[-1]


def test_image_has_a_health_check_and_starts_the_app_without_a_terminal(dockerfile):
    assert re.search(r"(?mi)^HEALTHCHECK\s", dockerfile)
    assert not re.search(r"(?mi)^HEALTHCHECK\s+NONE", dockerfile), "HEALTHCHECK NONE switches the check off"
    hc = re.search(r"(?mis)^HEALTHCHECK\s+(?:--\S+\s+)*CMD\s+(.*?)(?=^\S|\Z)", dockerfile.replace("\\\n", " "))
    assert hc and "app.main" in hc.group(1) and "health" in hc.group(1), "the check must run the app's own health command"
    cmd = re.findall(r"(?mi)^(?:CMD|ENTRYPOINT)\s+(.*)$", dockerfile)
    assert cmd and "app.main" in cmd[-1] and "reload" not in cmd[-1] and "-it" not in cmd[-1]


def _instructions(dockerfile):
    """Dockerfile lines with continuations joined and comments dropped."""
    text = dockerfile.replace("\\\n", " ")
    return [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]


def test_no_secret_is_baked_into_the_image(dockerfile):
    for line in _instructions(dockerfile):
        m = re.match(r"(?i)(ENV|ARG)\s+(.*)", line)
        if not m:
            continue
        pairs = re.findall(r"(\w+)(?:=|\s+)(\S+)", m.group(2)) if "=" not in m.group(2) else re.findall(r"(\w+)=(\S*)", m.group(2))
        for name, value in pairs:
            if re.search(r"(?i)KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL", name):
                assert not value, "%s holds a value in the image: %s" % (name, line)
    assert not re.search(r"sk-ant-[A-Za-z0-9_\-]{10,}", dockerfile)


def test_no_secret_file_is_copied_into_the_image(dockerfile):
    secret = re.compile(r"(^|/)(\.env(\.(?!example$)[^/]*)?|credentials[^/]*|[^/]*secret[^/]*|id_rsa[^/]*|[^/]*\.(pem|key))$", re.I)
    for line in _instructions(dockerfile):
        m = re.match(r"(?i)(COPY|ADD)\s+(.*)", line)
        if not m:
            continue
        words = [w for w in m.group(2).split() if not w.startswith("--")]
        for src in words[:-1]:
            assert not secret.search(src), "secret-looking file copied: %s" % line


def test_copying_the_whole_build_context_needs_a_dockerignore_that_drops_env_files(dockerfile, lab_dir):
    whole = [l for l in _instructions(dockerfile)
             if re.match(r"(?i)(COPY|ADD)\s+(--\S+\s+)*(\.|\./|\*)\s", l)]
    if whole:
        lines = {l.strip() for l in read(lab_dir, ".dockerignore").splitlines()}
        assert ".env" in lines and ".env.*" in lines, "COPY of the whole context: ignore .env and .env.* too"


def test_dependencies_install_without_a_cache(dockerfile):
    assert "pip install" in dockerfile and "--no-cache-dir" in dockerfile


def test_compose_passes_the_key_through_and_never_holds_a_value(compose):
    assert re.search(r"(?m)^\s*-\s*ANTHROPIC_API_KEY\s*$", compose), "pass ANTHROPIC_API_KEY through from the environment"
    assert not re.search(r"sk-ant-", compose)
    assert not re.search(r"ANTHROPIC_API_KEY\s*[=:]\s*\S", compose)


def test_compose_sets_the_turn_and_spend_caps_from_the_environment(compose):
    for name in ("COC_MAX_TURNS", "COC_MAX_BUDGET_USD", "COC_PROCESS_BUDGET_USD"):
        assert re.search(r"%s=\$\{%s:-[0-9.]+\}" % (name, name), compose), "%s needs an environment-overridable default" % name


def test_compose_hardens_the_container(compose):
    for needle in ("user:", "read_only: true", "cap_drop", "no-new-privileges:true", "healthcheck:"):
        assert needle in compose, needle
    assert "privileged: true" not in compose and "docker.sock" not in compose
    assert 'user: "0' not in compose and "user: root" not in compose
    assert not re.search(r"no-new-privileges:\s*false", compose)
    user = re.search(r"(?m)^\s*user:\s*[\"']?([^\"'\s]+)", compose).group(1)
    assert all(p not in ("0", "root") for p in user.split(":")), "compose user must not be root: %s" % user
    assert not re.search(r"(?m)^\s*read_only:\s*false", compose)


def test_compose_drops_every_capability_and_adds_none_back_and_stays_off_the_host(compose):
    assert re.search(r"(?m)^\s*cap_drop:\s*\n\s*-\s*ALL\s*$", compose), "cap_drop: ALL"
    assert "cap_add" not in compose and "network_mode: host" not in compose and "pid: host" not in compose
    for src in re.findall(r"(?m)^\s+-\s*([^\s:]+):/\S+\s*$", compose):
        assert not src.startswith(("/", ".", "~")), "host path mounted into the container: %s" % src


def test_the_compose_healthcheck_runs_the_apps_health_command_and_is_not_disabled(compose):
    block = compose[compose.index("healthcheck:"):]
    block = block[: block.find("\n    restart") if "\n    restart" in block else len(block)]
    assert "app.main" in block and "health" in block
    assert not re.search(r"(?m)^\s*disable:\s*true", block)


def test_compose_and_dockerfile_agree_on_the_port_the_health_check_uses(dockerfile, compose):
    env_port = re.search(r"COC_PORT=(\d+)", dockerfile)
    expose = re.search(r"(?mi)^EXPOSE\s+(\d+)", dockerfile)
    assert env_port and expose and env_port.group(1) == expose.group(1)
    mapped = re.findall(r"(?m)^\s*-\s*[\"']?(?:[\d.]+:)?\d+:(\d+)[\"']?\s*$", compose)
    assert mapped and all(m == expose.group(1) for m in mapped)


def test_compose_caps_default_no_looser_than_the_code_defaults(compose):
    limits = {"COC_MAX_TURNS": 8, "COC_MAX_BUDGET_USD": 0.25, "COC_PROCESS_BUDGET_USD": 5.0}
    for name, ceiling in limits.items():
        default = float(re.search(r"%s=\$\{%s:-([0-9.]+)\}" % (name, name), compose).group(1))
        assert 0 < default <= ceiling, "%s defaults to %s, above the code default %s" % (name, default, ceiling)


def test_compose_passes_the_approver_token_by_name_and_never_holds_a_value(compose):
    assert re.search(r"(?m)^\s*-\s*COC_APPROVER_TOKEN\s*$", compose), "pass COC_APPROVER_TOKEN through from the environment"
    assert not re.search(r"COC_APPROVER_TOKEN\s*[=:]\s*\S", compose)


def test_dockerignore_keeps_secrets_and_repo_state_out_of_the_build_context(lab_dir):
    lines = {l.strip() for l in read(lab_dir, ".dockerignore").splitlines() if l.strip() and not l.startswith("#")}
    assert ".env" in lines and ".git" in lines
    assert not any(l.startswith("!") and l != "!.env.example" for l in lines), "only .env.example may be re-included"


def test_env_example_has_no_real_values_and_lists_the_caps(lab_dir):
    text = read(lab_dir, ".env.example")
    assert re.search(r"(?m)^ANTHROPIC_API_KEY=\s*$", text)
    assert not re.search(r"sk-ant-[A-Za-z0-9_\-]{10,}", text)
    for name in ("COC_MAX_TURNS", "COC_MAX_BUDGET_USD", "COC_PROCESS_BUDGET_USD", "COC_APPROVER_TOKEN"):
        assert re.search(r"(?m)^%s=" % name, text), name
    assert re.search(r"(?m)^COC_APPROVER_TOKEN=\s*$", text), "a committed example must not hold a token"


def test_the_project_depends_on_the_anthropic_sdk_and_no_other_model_vendor(lab_dir):
    req = read(lab_dir, "requirements.txt").lower()
    assert "anthropic" in req
    for banned in ("litellm", "openai", "langchain", "langgraph", "google-generativeai", "ollama"):
        assert banned not in req
