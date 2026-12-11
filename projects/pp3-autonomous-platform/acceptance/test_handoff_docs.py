"""Direction, review and defense (MLO-11, 12, 13), and the deploy requirements SPEC 8 states in words.

Structural checks only. A person grades whether the review is honest and the defense is sound. The three root
documents (`adr.md`, `review-log.md`, `defense.md`) are read from LAB_DIR; the templates, the settings template and
the learner-facing documents are read from the project folder.
"""
import json
import os
import re

import pytest

from conftest import PROJECT, read_ignore, read_lab
from test_governance import PLACEHOLDERS, table_rows


def project_text(rel):
    with open(os.path.join(PROJECT, rel), encoding="utf-8") as fh:
        return fh.read()


def section(text, heading):
    m = re.search(r"(?is)^#{1,3}\s+[^\n]*%s[^\n]*\n(.*?)(?=^#{1,3}\s+\S|\Z)" % re.escape(heading), text, re.M)
    assert m, "missing section: %s" % heading
    return m.group(1)


def field(text, label):
    m = re.search(r"(?im)^\*\*%s[^\n]*?:\*\*[ \t]*(\S[^\n]*)$" % label, text)
    return m.group(1).strip() if m else ""


# ---- the templates -------------------------------------------------------------------------------------------------
def test_review_log_template_has_every_section_and_states_the_minimums_and_why():
    low = project_text("templates/review-log.md").lower()
    for needle in ("accountable owner", "plan-mode review", "diff review findings", "acceptance tests do not check",
                   "what i did not review", "spec and claude.md changes", "cost record", "sign-off",
                   "permission mode", "you write this log, not claude code"):
        assert needle in low, needle
    assert "at least eight findings" in low and "at least three" in low and "at least five" in low
    assert "capstone" in low and "pp-1 and pp-2" in low, "say why PP-3 asks for more than PP-1 and PP-2"


def test_adr_template_has_residual_risks_and_a_stakeholder_constraint_and_says_claude_may_draft_it():
    text = project_text("templates/adr.md")
    for heading in ("Alternatives considered", "Residual risks", "Stakeholder constraint", "Consequences"):
        assert re.search(r"(?m)^##\s+%s" % heading, text), heading
    assert "Claude Code may draft" in text and "you revise it" in text


def test_defense_template_covers_the_six_topics_the_recording_and_a_sign_off():
    text = project_text("templates/defense.md")
    for heading in ("Runtime", "Topology", "Model tier", "Deployment surface", "Cost", "Risk", "Sign-off"):
        assert re.search(r"(?m)^##\s+%s" % heading, text), heading
    low = text.lower()
    assert "recording" in low and "5 to 10 minute" in low and "accountable owner" in low
    assert "not claude code" in low


# ---- who writes what -----------------------------------------------------------------------------------------------
def test_settings_template_denies_claude_the_review_log_and_defense_and_allows_the_adr_draft():
    cfg = json.loads(project_text(".claude/settings.json.template"))["permissions"]
    for rule in ("Edit(review-log.md)", "Edit(defense.md)", "Edit(acceptance/**)", "Edit(eval/**)"):
        assert rule in cfg["deny"], rule
    allowed = " ".join(cfg["allow"] + cfg.get("ask", []))
    assert "review-log" not in allowed and "defense" not in allowed
    assert "Edit(adr.md)" in cfg["allow"]
    assert cfg.get("defaultMode") == "plan"


def test_readme_spec_and_claude_md_say_the_learner_writes_the_log_and_the_adr_is_a_draft():
    readme, spec, claude = project_text("README.md"), project_text("SPEC.md"), project_text("CLAUDE.md.template")
    for name, text in (("README", readme), ("SPEC", spec), ("CLAUDE.md.template", claude)):
        assert "review-log.md" in text and "adr.md" in text and "defense.md" in text, name
    assert re.search(r"[Yy]ou write that log, not Claude Code|[Yy]ou write it, not Claude Code", readme)
    assert re.search(r"[Yy]ou write it, not Claude Code", spec)
    assert re.search(r"(?i)never edit `review-log\.md`", claude)
    for text in (readme, spec, claude):
        assert re.search(r"(?i)draft", text) and re.search(r"(?i)revise", text)


def test_readme_explains_why_pp3_asks_for_more_than_pp1_and_pp2():
    readme = project_text("README.md")
    m = re.search(r"\*\*Review-log minimums\.\*\*[^\n]*", readme)
    assert m, "README needs a 'Review-log minimums' paragraph"
    low = m.group(0).lower()
    assert "pp-1 and pp-2" in low and "capstone" in low and "8 findings" in low


def test_architecture_defense_deliverable_appears_in_readme_spec_and_templates():
    readme, spec = project_text("README.md"), project_text("SPEC.md")
    assert "templates/defense.md" in readme and "defense.md" in spec
    assert re.search(r"(?i)architecture defense", readme) and re.search(r"(?i)architecture defense", spec)
    assert re.search(r"5 to 10 minute", readme) and re.search(r"5 to 10 minute", spec)


# ---- the three root documents, read from LAB_DIR -------------------------------------------------------------------
@pytest.mark.parametrize("path", ["adr.md", "review-log.md", "defense.md"])
def test_root_document_has_no_placeholders_or_empty_cells(path):
    text = read_lab(path)
    assert len(text) > 600, "too thin to be a finished document"
    assert not PLACEHOLDERS.search(text), PLACEHOLDERS.search(text).group(0)
    for row in table_rows(text):
        assert all(cell for cell in row), "empty table cell in %s: %s" % (path, row)


def test_root_adr_has_status_owner_two_alternatives_residual_risks_and_a_constraint():
    text = read_lab("adr.md")
    assert re.search(r"\*\*Status:\*\*\s*(Proposed|Accepted|Superseded)", text)
    assert re.search(r"\*\*Owner:\*\*\s*\w+(\s+\w+)+", text), "name an accountable owner"
    assert re.search(r"\*\*Date:\*\*\s*\d{4}-\d{2}-\d{2}", text)
    assert len(table_rows(section(text, "Alternatives"))) >= 3, "header plus at least two alternatives"
    assert re.search(r"(?m)^##\s+Residual risks", text) and re.search(r"(?m)^##\s+Stakeholder constraint", text)
    assert "single" in text.lower(), "name the single-agent alternative (Gate 1)"


def test_defense_has_an_owner_a_recording_line_all_six_topics_and_a_sign_off():
    text = read_lab("defense.md")
    assert re.search(r"\w+\s+\w+", field(text, "Accountable owner")), "name an accountable owner"
    assert len(field(text, "Recording")) >= 4, "say where the recording is"
    for topic in ("Runtime", "Topology", "Model tier", "Deployment surface", "Cost", "Risk"):
        body = section(text, topic)
        assert len(body.strip()) >= 80, "answer the %s topic in a few sentences" % topic
    assert re.search(r"(?m)^Name and role:\s*\w+(\s+\w+)+", section(text, "Sign-off"))
    assert re.search(r"(?m)^Date:\s*\d{4}-\d{2}-\d{2}", section(text, "Sign-off"))


def _findings_table(text):
    rows = table_rows(section(text, "Diff review findings"))
    assert len(rows) >= 2, "no findings table"
    return rows[0], rows[1:]


def test_review_log_has_an_owner_and_at_least_eight_findings_with_severity_and_a_decision():
    text = read_lab("review-log.md")
    assert re.search(r"\w+\s+\w+", field(text, "Accountable owner")), "name an accountable owner"
    header, rows = _findings_table(text)
    cols = [h.lower() for h in header]

    def col(word):
        idx = [i for i, h in enumerate(cols) if h.startswith(word)]
        assert idx, "findings table needs a %s column" % word
        return idx[0]

    sev, ev, dec = col("severity"), col("evidence"), col("decision")
    assert len(rows) >= 8, "at least eight findings, got %d" % len(rows)
    for r in rows:
        assert r[sev].lower() in ("blocker", "should fix", "note"), r[sev]
        assert r[dec].lower() in ("accepted", "changed", "rejected"), r[dec]
        assert len(r[ev]) >= 8, "evidence is what you saw or ran: %s" % r
    assert any(r[dec].lower() in ("changed", "rejected") for r in rows), "a review where everything is accepted needs an explanation"


def test_review_log_has_three_plan_mode_entries_five_test_gaps_and_a_sign_off():
    text = read_lab("review-log.md")
    plan = table_rows(section(text, "Plan-mode review"))
    assert len(plan) - 1 >= 3, "at least three plan-mode entries"
    gaps = re.findall(r"(?m)^\d+\.\s+\S[^\n]{20,}", section(text, "acceptance tests do not check"))
    assert len(gaps) >= 5, "at least five gaps, each with the risk accepted"
    assert re.search(r"(?m)^Name and role:\s*\w+(\s+\w+)+", section(text, "Sign-off"))
    assert len(section(text, "What I did not review").strip()) >= 40
    assert re.search(r"(?i)\bdocker\b", text), "say whether Docker was run"
    assert re.search(r"(?i)permission mode", text)


# ---- SPEC 8, the deploy requirements stated in words ---------------------------------------------------------------
@pytest.fixture
def compose():
    return read_lab("compose.yaml")


def test_every_non_secret_setting_in_env_example_reaches_the_container(compose):
    """A value in .env or the shell must not be silently ignored: each setting is passed as NAME=${NAME:-default}."""
    names = re.findall(r"(?m)^([A-Z][A-Z0-9_]*)=", read_lab(".env.example"))
    assert {"COC_OFFLINE", "COC_MAX_TURNS", "COC_MAX_BUDGET_USD"} <= set(names)
    for name in names:
        if name == "ANTHROPIC_API_KEY":
            continue
        assert re.search(r"-\s*%s=\$\{%s:-[^}]+\}" % (name, name), compose), \
            "%s is in .env.example but compose does not pass it as %s=${%s:-default}" % (name, name, name)


def test_the_safe_default_is_offline_and_the_cap_defaults_are_no_looser_than_the_code(compose):
    assert re.search(r"COC_OFFLINE=\$\{COC_OFFLINE:-1\}", compose), "offline must stay the default"
    turns = int(re.search(r"COC_MAX_TURNS=\$\{COC_MAX_TURNS:-(\d+)\}", compose).group(1))
    budget = float(re.search(r"COC_MAX_BUDGET_USD=\$\{COC_MAX_BUDGET_USD:-(\d+(?:\.\d+)?)\}", compose).group(1))
    assert 1 <= turns <= 20 and 0 < budget <= 1.00
    env = read_lab(".env.example")
    assert re.search(r"(?m)^COC_OFFLINE=1$", env)
    assert float(re.search(r"(?m)^COC_MAX_BUDGET_USD=(\S+)$", env).group(1)) <= 1.00


def test_the_key_is_a_bare_name_in_compose_and_empty_in_the_example(compose):
    assert re.search(r"(?m)^\s*-\s*ANTHROPIC_API_KEY\s*$", compose), "list the key as a bare name"
    assert re.search(r"(?m)^ANTHROPIC_API_KEY=\s*$", read_lab(".env.example"))


def test_compose_hardening_in_full(compose):
    assert not re.search(r"(?m)^\s*cap_add:", compose)
    assert not re.search(r"(?m)^\s*privileged:\s*true", compose)
    assert "docker.sock" not in compose
    assert not re.search(r"network_mode:\s*[\"']?host|pid:\s*[\"']?host", compose)
    assert not re.search(r"(?m)^\s*ports:", compose), "the platform is headless: publish no port"
    assert re.search(r"(?m)^\s*restart:\s*[\"']?no[\"']?\s*$", compose), "the spend cap is per process, so do not restart"
    assert re.search(r"(?m)^\s*(mem_limit|memory):\s*\S+", compose) and re.search(r"(?m)^\s*pids_limit:\s*\d+", compose)
    for vol in re.findall(r"(?m)^\s*-\s*([^\s#]+:/[^\s#]*)\s*$", compose):
        host = vol.split(":")[0]
        if host.startswith(("/", ".", "~")):
            assert vol.endswith(":ro"), "host mount must be read-only: %s" % vol
            assert host.rstrip("/").endswith("tasks"), "mount only the tasks folder: %s" % vol
    tmpfs = re.search(r"(?m)^\s*-\s*(/tmp\S*)\s*$", compose)
    assert tmpfs and "noexec" in tmpfs.group(1) and "nosuid" in tmpfs.group(1)


def test_dockerignore_re_includes_only_the_example_env():
    lines = [l.strip() for l in read_ignore().splitlines() if l.strip() and not l.startswith("#")]
    assert ".env" in lines and ".env.*" in lines and ".git" in lines
    assert [l for l in lines if l.startswith("!")] in ([], ["!.env.example"])


def test_the_non_root_user_is_created_without_a_login_shell():
    text = read_lab("Dockerfile").replace("\\\n", " ")
    adds = re.findall(r"(?mi)^RUN\s+.*?(?:useradd|adduser)\b[^\n]*", text)
    assert adds, "create the non-root user in the Dockerfile"
    assert any(re.search(r"(--shell|-s)\s+/(usr/)?s?bin/(nologin|false)", a) for a in adds)
