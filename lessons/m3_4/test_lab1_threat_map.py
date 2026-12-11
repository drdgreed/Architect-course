# Acceptance tests for M3.4 Lab 1: the OWASP-to-COC threat map. Reads threat-map.json from LAB_DIR.
import json
import os

import pytest

OWASP_2025 = {
    "LLM01": "Prompt Injection", "LLM02": "Sensitive Information Disclosure", "LLM03": "Supply Chain",
    "LLM04": "Data and Model Poisoning", "LLM05": "Improper Output Handling", "LLM06": "Excessive Agency",
    "LLM07": "System Prompt Leakage", "LLM08": "Vector and Embedding Weaknesses", "LLM09": "Misinformation",
    "LLM10": "Unbounded Consumption",
}


@pytest.fixture(scope="module")
def tmap():
    path = os.path.join(os.environ.get("LAB_DIR", os.getcwd()), "threat-map.json")
    with open(path) as f:
        return json.load(f)


def test_all_ten_risks_present_once_with_the_official_titles(tmap):
    assert sorted(e["id"] for e in tmap) == sorted(OWASP_2025)
    for e in tmap:
        assert e["title"] == OWASP_2025[e["id"]]


def test_every_entry_names_a_component_an_attack_path_and_a_control(tmap):
    for e in tmap:
        assert len(e["coc_component"].split()) >= 2, (e["id"], "coc_component")
        for k in ("attack_path", "control"):
            assert isinstance(e[k], str) and len(e[k].split()) >= 4, (e["id"], k)
        assert e["residual_risk"] in {"low", "medium", "high"}


def test_ranks_are_unique_one_to_ten_and_follow_likelihood_times_impact(tmap):
    assert sorted(e["rank"] for e in tmap) == list(range(1, 11))
    ordered = sorted(tmap, key=lambda e: e["rank"])
    scores = [e["likelihood"] * e["impact"] for e in ordered]
    assert scores == sorted(scores, reverse=True)
    for e in tmap:
        assert 1 <= e["likelihood"] <= 5 and 1 <= e["impact"] <= 5


def test_the_indirect_injection_path_is_named(tmap):
    e = [x for x in tmap if x["id"] == "LLM01"][0]
    assert "indirect" in e["attack_path"].lower()


def test_token_and_quota_exhaustion_is_ranked_not_ignored(tmap):
    e = [x for x in tmap if x["id"] == "LLM10"][0]
    assert any(w in e["control"].lower() for w in ("budget", "quota", "max turns"))
