"""Acceptance tests, M3.8 Lab 1. Offline. Facts come from the dated surface_facts.json."""
import json
import os

import surface_selector as s


def test_needing_batches_and_compliance_api_excludes_bedrock_and_foundry():
    r = s.select_surface(["batches", "compliance_api"])
    assert "bedrock" in r["rejected"] and "foundry" in r["rejected"]
    assert "claude_api" in r["eligible"]


def test_unconfirmed_surface_is_conditional_not_eligible():
    # Foundry ZDR is "verify" in the facts file (the Foundry and retention pages do not state it).
    r = s.select_surface([], zdr=True)
    assert "foundry" in r["conditional"] and "foundry" not in r["eligible"]
    assert "zdr: verify" in r["conditional"]["foundry"]
    # claude_platform_aws has "partial" Admin API (only some endpoints), so it is conditional too.
    r = s.select_surface(["admin_api"])
    assert "claude_platform_aws" in r["conditional"]
    assert "claude_platform_aws" not in r["eligible"]


def test_mcp_connector_is_listed_on_three_more_surfaces_as_beta():
    # MCP connector page, supportedPlatforms, read 2026-12-09: Claude Platform on AWS, Google (Anthropic
    # managed) and Microsoft Foundry are all "beta"; Bedrock and Google (Google managed) do not support it.
    r = s.select_surface(["mcp_connector"])
    for name in ("claude_api", "claude_platform_aws", "google_anthropic", "foundry"):
        assert name in r["eligible"], name
    assert {"bedrock", "google_google_managed"} <= set(r["rejected"])


def test_google_anthropic_managed_has_agent_skills_and_only_some_admin_endpoints():
    # Agent Skills page: "Claude Models on Google Cloud (Anthropic managed): stable". Admin API page lists
    # only some endpoints and says API keys, including Admin API keys, are not supported.
    assert "google_anthropic" in s.select_surface(["agent_skills"])["eligible"]
    assert "google_anthropic" in s.select_surface(["admin_api"])["conditional"]


def test_google_managed_lacks_the_features_its_page_lists_as_unsupported():
    # Google (Google managed) page, "Features not supported", read 2026-12-09.
    for feat in ("batches", "compliance_api", "agent_skills", "mcp_connector", "admin_api", "managed_agents"):
        r = s.select_surface([feat])
        assert "google_google_managed" in r["rejected"], feat
        assert "google_google_managed" not in r["eligible"] and "google_google_managed" not in r["conditional"]


def test_managed_agents_excludes_foundry_and_google_managed():
    r = s.select_surface(["managed_agents"])
    assert {"foundry", "google_google_managed"} <= set(r["rejected"])
    assert "bedrock" in r["eligible"]


def test_zdr_with_managed_agents_rejects_every_surface():
    r = s.select_surface(["managed_agents"], zdr=True)
    assert r["eligible"] == [] and r["conditional"] == {}
    assert r["deciding_constraint"] == "zdr+managed_agents"


def test_deciding_constraint_is_the_one_that_removes_the_most_surfaces():
    r = s.select_surface(["batches", "admin_api", "compliance_api"])
    assert r["deciding_constraint"] in ("batches", "admin_api", "compliance_api")
    counts = {}
    for rs in r["rejected"].values():
        for x in rs:
            counts[x] = counts.get(x, 0) + 1
    assert counts[r["deciding_constraint"]] == max(counts.values())


def test_no_rejections_means_no_deciding_constraint():
    assert s.select_surface([])["deciding_constraint"] is None


def test_us_only_residency_adds_a_note_on_cloud_surfaces():
    r = s.select_surface([], us_only=True)
    assert any("residency" in n for n in r["conditional"]["bedrock"])
    assert "claude_api" in r["eligible"]


def test_partial_feature_is_conditional():
    r = s.select_surface(["agent_skills"])
    assert "foundry" in r["conditional"]


def test_facts_file_is_dated():
    here = os.path.dirname(os.path.abspath(s.__file__))
    note = json.load(open(os.path.join(here, "surface_facts.json")))["_note"]
    assert "2026-" in note and "Re-check" in note
