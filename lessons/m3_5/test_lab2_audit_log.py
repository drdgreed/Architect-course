"""Acceptance tests, M3.5 Lab 2. Offline."""
import json

import pytest

from audit_log import AuditLog, redact

EVENT = dict(actor="agent:refund-worker", action="issue_refund_small",
             result="pending_approval", trace_id="t-123", model_id="claude-sonnet-5-5")


def make(tmp_path):
    return AuditLog(str(tmp_path / "audit.jsonl"), clock=lambda: "2026-12-09T00:00:00+00:00")


def test_append_returns_chained_records(tmp_path):
    log = make(tmp_path)
    r1 = log.append(EVENT)
    r2 = log.append(EVENT)
    assert r2["prev_hash"] == r1["hash"]
    assert r1["prev_hash"] != r1["hash"]
    assert r1["ts"] == "2026-12-09T00:00:00+00:00"


def test_clean_log_verifies(tmp_path):
    log = make(tmp_path)
    for _ in range(4):
        log.append(EVENT)
    assert log.verify() == (True, None)


def test_edit_is_detected_and_located(tmp_path):
    log = make(tmp_path)
    for _ in range(4):
        log.append(EVENT)
    p = tmp_path / "audit.jsonl"
    lines = p.read_text().splitlines()
    rec = json.loads(lines[2])
    rec["result"] = "approved"
    lines[2] = json.dumps(rec, sort_keys=True)
    p.write_text("\n".join(lines) + "\n")
    ok, bad = log.verify()
    assert ok is False and bad == 2


def test_deleted_line_is_detected(tmp_path):
    log = make(tmp_path)
    for _ in range(3):
        log.append(EVENT)
    p = tmp_path / "audit.jsonl"
    lines = p.read_text().splitlines()
    del lines[1]
    p.write_text("\n".join(lines) + "\n")
    assert log.verify()[0] is False


@pytest.mark.parametrize("field", ["actor", "action", "result", "trace_id", "model_id"])
def test_required_fields_enforced(tmp_path, field):
    log = make(tmp_path)
    ev = dict(EVENT)
    ev.pop(field)
    with pytest.raises(ValueError):
        log.append(ev)


def test_pii_is_redacted_before_write(tmp_path):
    log = make(tmp_path)
    ev = dict(EVENT, note="customer jo@example.test paid with 4111 1111 1111 1111")
    log.append(ev)
    text = (tmp_path / "audit.jsonl").read_text()
    assert "jo@example.test" not in text
    assert "4111" not in text
    assert "REDACTED" in text


def test_pii_is_redacted_in_nested_dicts_and_lists(tmp_path):
    log = make(tmp_path)
    ev = dict(EVENT, detail={"contacts": ["jo@example.test", {"alt": "kim@example.test"}],
                             "payment": {"card": "4111 1111 1111 1111"}})
    log.append(ev)
    text = (tmp_path / "audit.jsonl").read_text()
    assert "example.test" not in text
    assert "4111" not in text
    assert text.count("REDACTED") >= 3
    assert log.verify() == (True, None)


def test_redact_function():
    assert "@" not in redact("write to a.b@example.test now")


def test_no_update_or_delete_api():
    for name in ("update", "delete", "remove", "rewrite", "truncate"):
        assert not hasattr(AuditLog, name)
