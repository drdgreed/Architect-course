"""Acceptance tests, M3.5 Lab 3. Offline. The facts file is provided and dated."""
import json
import os

import pytest

import obligations as o


def sev(findings, req):
    return {f.requirement + ":" + f.severity for f in findings if f.requirement == req}


def test_unknown_surface_raises():
    with pytest.raises(KeyError):
        o.check({}, "nowhere")


def test_zdr_with_managed_agents_is_a_blocker_everywhere():
    for s in ("claude_api", "bedrock", "claude_platform_aws"):
        assert "managed_agents:blocker" in sev(o.check({"zdr": True, "managed_agents": True}, s), "managed_agents")


def test_managed_agents_missing_on_foundry():
    assert "managed_agents:blocker" in sev(o.check({"managed_agents": True}, "foundry"), "managed_agents")


def test_managed_agents_ok_on_api_without_zdr():
    assert "managed_agents:ok" in sev(o.check({"managed_agents": True}, "claude_api"), "managed_agents")


def test_audit_export_blocked_on_bedrock_foundry_and_google_managed():
    for s in ("bedrock", "foundry", "google_google_managed"):
        assert "audit_export:blocker" in sev(o.check({"audit_export": True}, s), "audit_export")


def test_audit_export_ok_on_claude_api():
    assert "audit_export:ok" in sev(o.check({"audit_export": True}, "claude_api"), "audit_export")


def test_batches_unavailable_on_bedrock_foundry_and_google_managed():
    for s in ("bedrock", "foundry", "google_google_managed"):
        assert "bulk_scoring:blocker" in sev(o.check({"bulk_scoring": True}, s), "bulk_scoring")


def test_batches_conflict_with_zdr():
    f = o.check({"bulk_scoring": True, "zdr": True}, "claude_api")
    assert any(x.requirement == "bulk_scoring" and x.severity == "blocker" for x in f)


def test_unconfirmed_facts_surface_as_verify_not_ok():
    # Foundry's ZDR fact is "verify" in the facts file: it must never come back as ok or mitigation.
    f = o.check({"zdr": True}, "foundry")
    assert sev(f, "zdr") == {"zdr:verify"}


def test_us_only_inference_is_a_parameter_on_claude_api_only():
    assert "us_only_inference:ok" in sev(o.check({"us_only_inference": True}, "claude_api"), "us_only_inference")
    assert "us_only_inference:mitigation" in sev(o.check({"us_only_inference": True}, "bedrock"), "us_only_inference")


def test_facts_file_is_dated_and_flags_recheck():
    here = os.path.dirname(os.path.abspath(o.__file__))
    data = json.load(open(os.path.join(here, "platform_facts.json")))
    assert "2026-" in data["_note"] and "Re-check" in data["_note"]
