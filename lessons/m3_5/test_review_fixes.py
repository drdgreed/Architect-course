"""Regression tests for review findings R-m3b-14, -15 and -16. Public behaviour only, so a learner's own
authority.py, audit_log.py and obligations.py are held to the same rules."""
import threading

import pytest

import audit_log as al
import authority as a
import obligations as o


# R-m3b-14
def test_a_named_refund_rule_is_not_priced_by_amount_alone():
    assert a.required_approver("issue_refund_above_500", 10) == a.Approver.HUMAN_FINANCE
    assert a.required_approver("issue_refund_large", 10) == a.Approver.HUMAN_MANAGER


def test_a_refund_named_rule_still_escalates_with_amount():
    assert a.required_approver("issue_refund_small", 600) == a.Approver.HUMAN_FINANCE


def test_an_invented_refund_action_is_blocked():
    assert a.required_approver("issue_refund_bypass", 600) == a.Approver.BLOCKED


@pytest.mark.parametrize("bad", [-300, float("nan"), float("inf"), True, "10", None])
def test_a_bad_amount_is_an_error_not_the_cheapest_approver(bad):
    with pytest.raises(ValueError):
        a.required_approver("issue_refund_small", bad)


# R-m3b-15
EVENT = dict(actor="agent", action="lookup", result="ok", trace_id="t1", model_id="claude-haiku-5-5")


def test_a_torn_last_line_fails_verify_instead_of_raising(tmp_path):
    p = tmp_path / "audit.jsonl"
    log = al.AuditLog(str(p))
    log.append(EVENT)
    log.append(EVENT)
    with open(p, "a") as f:
        f.write('{"actor": "age')
    assert log.verify() == (False, 2)
    with pytest.raises(ValueError):
        log.append(EVENT)             # refuses to extend a damaged chain, with a clear error


def test_tuple_values_are_redacted(tmp_path):
    log = al.AuditLog(str(tmp_path / "audit.jsonl"))
    log.append(dict(EVENT, contacts=("a@b.example",)))
    assert "a@b.example" not in (tmp_path / "audit.jsonl").read_text()


def test_a_missing_file_does_not_verify_as_clean(tmp_path):
    ok, _ = al.AuditLog(str(tmp_path / "nothing.jsonl")).verify()
    assert ok is False


def test_long_numeric_trace_ids_are_kept(tmp_path):
    log = al.AuditLog(str(tmp_path / "audit.jsonl"))
    rec = log.append(dict(EVENT, trace_id="1733750000000123"))
    assert rec["trace_id"] == "1733750000000123"
    log.append(dict(EVENT, note="card 4111 1111 1111 1111"))
    assert "4111" not in (tmp_path / "audit.jsonl").read_text()


def test_two_writers_do_not_fork_the_chain(tmp_path):
    log = al.AuditLog(str(tmp_path / "audit.jsonl"))

    def work():
        for _ in range(25):
            log.append(EVENT)
    threads = [threading.Thread(target=work) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert log.verify() == (True, None)
    assert len((tmp_path / "audit.jsonl").read_text().splitlines()) == 50


# R-m3b-16
def test_an_unknown_requirement_name_is_an_error():
    with pytest.raises((ValueError, KeyError)):
        o.check({"zdrr": True, "manged_agents": True}, "bedrock")


# R2-m3b-04
def test_event_fields_named_like_the_chain_fields_are_refused_and_log_stays_valid(tmp_path):
    log = al.AuditLog(str(tmp_path / "a.jsonl"))
    log.append(dict(EVENT))
    for key in ("hash", "prev_hash", "event_id", "ts"):
        with pytest.raises(ValueError):
            log.append(dict(EVENT, **{key: "x"}))
    assert log.verify() == (True, None)
    log.append(dict(EVENT, file_checksum="abc"))
    assert log.verify() == (True, None)


# R2-m3b-22
def test_redaction_keeps_the_separator_and_leaves_non_card_numbers(tmp_path):
    log = al.AuditLog(str(tmp_path / "a.jsonl"))
    rec = log.append(dict(EVENT, note="card 4111 1111 1111 1111 mail jo@example.test"))
    assert "[REDACTED_NUMBER] mail" in rec["note"]                    # the space after the card survives
    rec = log.append(dict(EVENT, note="tracking 1234567890123456 shipped"))   # 16 digits, fails Luhn
    assert "1234567890123456" in rec["note"]
