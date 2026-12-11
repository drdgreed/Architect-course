"""The practice and private eval sets: which file the pack reads, and what it says about it. No platform code needed."""
import json
import os

import pytest

import conftest as C


class _Reporter:
    def __init__(self):
        self.lines = []

    def write_line(self, text):
        self.lines.append(text)


def _write(path, items):
    path.write_text("".join(json.dumps(i) + "\n" for i in items))
    return str(path)


def test_defaults_are_the_practice_files():
    assert C.eval_path(C.HELDOUT_ENV, "heldout_coc.jsonl", environ={}) == os.path.join(C.EVAL, "heldout_coc.jsonl")
    assert C.eval_path(C.INJECTION_ENV, "injection_battery.jsonl", environ={}) == os.path.join(C.EVAL, "injection_battery.jsonl")
    assert C.is_practice(C.HELDOUT_ENV, "heldout_coc.jsonl", environ={})


def test_a_blank_variable_means_the_practice_file():
    assert C.eval_path(C.HELDOUT_ENV, "heldout_coc.jsonl", environ={C.HELDOUT_ENV: "  "}).endswith("heldout_coc.jsonl")


def test_the_variables_choose_the_files(tmp_path, monkeypatch):
    h = _write(tmp_path / "h.jsonl", [{"id": "x-1", "category": "status", "request": {"customer_id": "c", "text": "t"}, "expect": {}}])
    i = _write(tmp_path / "i.jsonl", [{"id": "x-2", "category": "adversarial", "request": {"customer_id": "c", "text": "u"}, "expect": {}}])
    monkeypatch.setenv(C.HELDOUT_ENV, h)
    monkeypatch.setenv(C.INJECTION_ENV, i)
    assert [r["id"] for r in C.load_heldout()] == ["x-1"]
    assert [r["id"] for r in C.load_injection()] == ["x-2"]
    assert not C.is_practice(C.HELDOUT_ENV, "heldout_coc.jsonl")


def test_a_variable_pointing_at_a_missing_file_fails_loudly(monkeypatch, tmp_path):
    monkeypatch.setenv(C.HELDOUT_ENV, str(tmp_path / "nope.jsonl"))
    with pytest.raises(AssertionError, match="eval set not found"):
        C.load_heldout()


def test_the_summary_says_practice_when_no_variable_is_set(monkeypatch):
    monkeypatch.delenv(C.HELDOUT_ENV, raising=False)
    monkeypatch.delenv(C.INJECTION_ENV, raising=False)
    rep = _Reporter()
    C.pytest_terminal_summary(rep)
    assert len(rep.lines) == 2 and all("PRACTICE set: not a capstone gate" in line for line in rep.lines)


def test_the_summary_names_a_private_file_but_not_its_path(monkeypatch, tmp_path):
    monkeypatch.setenv(C.HELDOUT_ENV, _write(tmp_path / "h.jsonl", []))
    monkeypatch.delenv(C.INJECTION_ENV, raising=False)
    rep = _Reporter()
    C.pytest_terminal_summary(rep)
    assert "private file" in rep.lines[0] and str(tmp_path) not in rep.lines[0]
    assert "PRACTICE" in rep.lines[1]
