"""Acceptance tests, M3.5 Lab 5a. Checks the structure of risk-register.md, not its judgment.
Your review-log.md carries the judgment."""
import datetime
import os
import re

from conftest import LAB_DIR

PATH = os.path.join(LAB_DIR, "risk-register.md")
LEVELS = {"low", "medium", "high"}


def rows():
    out = []
    for line in open(PATH).read().splitlines():
        if re.match(r"^\|\s*R-\d+", line):
            out.append([c.strip() for c in line.strip().strip("|").split("|")])
    return out


def test_file_exists():
    assert os.path.exists(PATH)


def test_header_has_the_eight_columns():
    header = [l for l in open(PATH).read().splitlines() if l.startswith("| ID")]
    assert header, "no header row starting with | ID"
    cols = [c.strip().lower() for c in header[0].strip().strip("|").split("|")]
    assert cols == ["id", "risk", "source", "likelihood", "impact", "owner", "control", "review date"]


def test_at_least_five_risks_each_row_filled():
    rs = rows()
    assert len(rs) >= 5
    for r in rs:
        assert len(r) == 8 and all(r), r


def test_ids_unique():
    ids = [r[0] for r in rows()]
    assert len(ids) == len(set(ids))


def test_likelihood_and_impact_use_the_vocabulary():
    for r in rows():
        assert r[3].lower() in LEVELS and r[4].lower() in LEVELS, r


def test_owner_is_a_role_not_a_model():
    for r in rows():
        assert not re.search(r"\b(ai|claude|agent|model|team)\b", r[5].lower()), r


def test_review_dates_are_iso_dates():
    for r in rows():
        datetime.date.fromisoformat(r[7])


def test_every_high_impact_risk_names_a_real_control():
    for r in rows():
        if r[4].lower() == "high":
            assert len(r[6]) >= 25 and r[6].lower() not in ("none", "accept", "tbd"), r


def test_register_covers_the_three_bias_or_quality_sources_and_a_security_risk():
    text = " ".join(" ".join(r) for r in rows()).lower()
    assert "injection" in text or "poison" in text
    assert "data" in text and "evaluation" in text and ("prompt" in text or "model" in text)
