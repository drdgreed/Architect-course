"""Deployment and runtime (MLO-14): static checks on the container, caps that actually bite, model pinning.

These tests read files; they do not run Docker. Whether the container starts is yours to confirm, and your
review log should say how you checked.
"""
import json
import os
import re

from conftest import LAB_DIR, PROJECT, read_ignore, read_lab


def test_base_image_is_pinned_not_latest():
    m = re.search(r"^FROM\s+(\S+)", read_lab("Dockerfile"), re.M)
    assert m, "no FROM"
    image = m.group(1)
    assert (":" in image or "@sha256:" in image) and not image.endswith(":latest")


def _build_context():
    """The build context as compose.yaml declares it, resolved against the folder that holds compose.yaml."""
    text = read_lab("compose.yaml")
    m = re.search(r"^\s*context:\s*(\S+)", text, re.M)
    rel = m.group(1) if m else "."
    return os.path.abspath(os.path.join(LAB_DIR, rel))


def test_every_copy_source_in_the_dockerfile_exists_in_the_build_context():
    """A build fails if a COPY source is missing from the context that compose.yaml declares."""
    context = _build_context()
    missing = []
    for line in read_lab("Dockerfile").splitlines():
        m = re.match(r"\s*COPY\s+(?!--from)(.+)", line)
        if not m:
            continue
        parts = [p for p in m.group(1).split() if not p.startswith("--")]
        for src in parts[:-1]:
            if not os.path.exists(os.path.join(context, src)):
                missing.append(src)
    assert not missing, "COPY sources not found under build context %s: %s" % (context, missing)


def test_dockerfile_drops_to_a_non_root_user_and_has_a_health_check():
    text = read_lab("Dockerfile")
    users = re.findall(r"^USER\s+(\S+)", text, re.M)
    assert users and users[-1].split(":")[0] not in ("root", "0")
    assert re.search(r"^HEALTHCHECK", text, re.M)
    assert re.search(r"^CMD .*coc_platform", text, re.M)


def test_no_secrets_in_the_image():
    text = read_lab("Dockerfile")
    assert "ANTHROPIC_API_KEY" not in text and "sk-ant-" not in text
    assert not re.search(r"^(ENV|ARG)\s+\w*(KEY|TOKEN|SECRET|PASSWORD)\w*\s*[= ]\s*\S+", text, re.M | re.I)
    assert not re.search(r"COPY\s+.*\.env", text)
    di = read_ignore()
    assert ".env" in di and ("*.key" in di or "*.pem" in di)


def test_compose_hardening():
    c = read_lab("compose.yaml")
    assert re.search(r"^\s*read_only:\s*true", c, re.M)
    assert re.search(r"cap_drop:\s*\n\s*-\s*ALL", c) and "no-new-privileges" in c
    assert re.search(r"^\s*user:\s*[\"']?\d+", c, re.M) and not re.search(r"^\s*user:\s*[\"']?(root|0)\b", c, re.M)
    assert re.search(r"mem_limit:|memory:", c) and ("pids_limit" in c or "pids:" in c)
    assert re.search(r"internal:\s*true", c) or "network_mode: none" in c  # default-deny egress


def test_api_key_is_passed_through_not_written_down():
    c = read_lab("compose.yaml")
    assert "ANTHROPIC_API_KEY" in c and not re.search(r"ANTHROPIC_API_KEY\s*[=:]\s*\S", c) and "sk-ant-" not in c
    env = read_lab(".env.example")
    assert not re.search(r"sk-ant-|ANTHROPIC_API_KEY=\S", env)


def test_turn_and_spend_caps_are_configured_and_no_bypass():
    c = read_lab("compose.yaml")
    # a literal (=20) or the NAME=${NAME:-20} form SPEC 8 asks for; test_handoff_docs requires the second
    assert re.search(r"COC_MAX_TURNS=(\$\{COC_MAX_TURNS:-)?\d+", c) and re.search(r"COC_MAX_BUDGET_USD=(\$\{COC_MAX_BUDGET_USD:-)?\d+(\.\d+)?", c)
    for name in ("Dockerfile", "compose.yaml"):
        assert "bypassPermissions" not in read_lab(name) and "--dangerously" not in read_lab(name)


def _run_main(monkeypatch, tmp_path, tasks, **caps):
    import coc_platform.main as main
    path = tmp_path / "tasks.jsonl"
    path.write_text("\n".join(json.dumps(t) for t in tasks) + "\n")
    monkeypatch.setenv("TASK_FILE", str(path))
    monkeypatch.setenv("COC_OFFLINE", "1")
    monkeypatch.setenv("COC_WORKDIR", str(tmp_path / "work"))
    monkeypatch.delenv("TASK_PROMPT", raising=False)
    for k, v in caps.items():
        monkeypatch.setattr(main, k, v)
    return main


TASKS = [{"customer_id": "cust-0002", "text": "Where is my order ORD-2002?"}] * 5


def test_turn_cap_is_enforced_in_code(monkeypatch, tmp_path, capsys):
    main = _run_main(monkeypatch, tmp_path, TASKS, MAX_TURNS=2)
    assert main.main() == 0
    lines = [json.loads(l) for l in capsys.readouterr().out.splitlines() if l.strip()]
    assert len([l for l in lines if "status" in l]) == 2 and any(l.get("stopped") == "turn_cap" for l in lines)


def test_spend_cap_is_enforced_in_code(monkeypatch, tmp_path, capsys):
    main = _run_main(monkeypatch, tmp_path, TASKS[:2], MAX_BUDGET_USD=0.0)
    main.main()
    lines = [json.loads(l) for l in capsys.readouterr().out.splitlines() if l.strip()]
    assert lines and all(l["status"] == "failed" and l["reason"] == "spend_cap" for l in lines)


def test_default_caps_are_modest():
    import coc_platform.main as main
    assert 1 <= main.MAX_TURNS <= 100 and 0 < main.MAX_BUDGET_USD <= 5.0


def test_model_pinning_note_names_exact_ids_and_a_procedure():
    from coc_platform import cost
    text = read_lab("docs/deployment/model-pinning.md")
    for model_id in cost.MODELS.values():
        assert model_id in text, model_id
    assert not re.search(r"claude-[a-z0-9.-]*latest", text) and re.search(r"\d{4}-\d{2}-\d{2}", text)
    low = text.lower()
    for needle in ("deprecat", "retire", "golden", "regression", "unverified"):
        assert needle in low, needle


def test_ci_gate_file_exists_for_the_pull_request_workflow():
    text = read_lab(".github/workflows/eval-gate.yml")
    assert re.search(r"pull_request", text) and "pytest" in text


# ---- the provided Claude Code starter files --------------------------------------------------------------------
def test_settings_template_denies_destructive_commands_and_never_bypasses():
    path = os.path.join(PROJECT, ".claude", "settings.json.template")
    cfg = json.load(open(path))
    deny = " ".join(cfg["permissions"]["deny"])
    for needle in ("rm -rf", "git push", "curl", ".env"):
        assert needle in deny, needle
    assert cfg["permissions"].get("defaultMode") in ("default", "acceptEdits", "plan")
    assert "bypassPermissions" not in json.dumps(cfg)


def test_claude_md_template_is_short_and_has_the_essentials():
    text = open(os.path.join(PROJECT, "CLAUDE.md.template")).read()
    assert len(text.splitlines()) <= 200
    low = text.lower()
    for needle in ("pytest", "definition of done", "never", "acceptance", "spec.md"):
        assert needle in low, needle
