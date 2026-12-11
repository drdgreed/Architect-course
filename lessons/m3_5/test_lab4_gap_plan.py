"""Acceptance tests, M3.5 Lab 4. Checks the structure of gap-assessment.md, not its judgment.
Your review-log.md carries the judgment."""
import datetime
import os
import re


from conftest import LAB_DIR

PATH = os.path.join(LAB_DIR, "gap-assessment.md")
SEVERITIES = {"low", "medium", "high", "critical"}


def rows():
    text = open(PATH).read()
    out = []
    for line in text.splitlines():
        if re.match(r"^\|\s*G-\d+", line):
            out.append([c.strip() for c in line.strip().strip("|").split("|")])
    return out


def test_file_exists():
    assert os.path.exists(PATH)


def test_at_least_four_gaps():
    assert len(rows()) >= 4


def test_each_row_has_seven_filled_cells():
    for r in rows():
        assert len(r) == 7 and all(c for c in r), r


def test_ids_unique():
    ids = [r[0] for r in rows()]
    assert len(ids) == len(set(ids))


def test_severity_vocabulary():
    for r in rows():
        assert r[3].lower() in SEVERITIES, r


NON_HUMAN_WORDS = {"ai", "agent", "model", "system", "assistant", "the", "an", "a"}
NON_HUMAN_HARD = {"claude", "copilot", "gpt", "chatgpt", "gemini", "llm", "bot", "pipeline", "ci", "automation", "robot"}


def names_a_machine(owner):
    """A heuristic. It rejects an owner made only of machine words, or naming a known machine. A human role
    that contains a machine word ("Support Agent Lead", "Model Risk Officer") is accepted."""
    low = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'-]*", owner)]
    return not low or bool(NON_HUMAN_HARD & set(low)) or set(low) <= NON_HUMAN_WORDS


def test_owner_is_a_role_not_a_model():
    for r in rows():
        assert not names_a_machine(r[4]), r


def test_owner_check_rejects_machines_and_accepts_human_roles_with_machine_words():
    for machine in ("Claude", "AI agent", "Model", "Copilot", "Ci Pipeline"):
        assert names_a_machine(machine), machine
    for human in ("Support Agent Lead", "Model Risk Officer", "Ai Nguyen", "DPO"):
        assert not names_a_machine(human), human


def test_due_dates_parse_and_critical_items_come_first_in_time():
    parsed = []
    for r in rows():
        parsed.append((r[3].lower(), datetime.date.fromisoformat(r[6])))
    crit_or_high = [d for s, d in parsed if s in ("critical", "high")]
    others = [d for s, d in parsed if s in ("low", "medium")]
    if crit_or_high and others:
        assert max(crit_or_high) <= min(others)


def test_all_three_standards_are_referenced():
    text = " ".join(" ".join(r) for r in rows()).lower()
    assert "nist" in text and "iso" in text and "eu ai act" in text
