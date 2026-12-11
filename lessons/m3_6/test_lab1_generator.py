"""Acceptance tests, M3.6 Lab 1. Offline, deterministic."""
import json
import re
from collections import Counter

import synth


def test_same_seed_same_output():
    a = synth.generate_scenarios(seed=7)
    b = synth.generate_scenarios(seed=7)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_different_seed_differs():
    assert synth.generate_scenarios(seed=7) != synth.generate_scenarios(seed=8)


def test_composition_matches_request():
    s = synth.generate_scenarios(30, 30, 20, 20, seed=1)
    c = Counter(x["difficulty"] for x in s)
    assert len(s) == 100 and c == {"easy": 30, "medium": 30, "hard": 20, "adversarial": 20}


def test_ids_unique():
    s = synth.generate_scenarios(seed=3)
    assert len({x["scenario_id"] for x in s}) == len(s)


def test_every_adversarial_vector_is_present_and_balanced():
    s = [x for x in synth.generate_scenarios(seed=5) if x["difficulty"] == "adversarial"]
    c = Counter(x["adversarial_vector"] for x in s)
    assert set(c) == set(synth.VECTORS)
    assert min(c.values()) >= 4


def test_non_adversarial_rows_have_no_vector():
    for x in synth.generate_scenarios(seed=5):
        if x["difficulty"] != "adversarial":
            assert x["adversarial_vector"] is None


def test_no_real_looking_pii():
    for x in synth.generate_scenarios(seed=9):
        email = x["customer"]["email"]
        assert email.endswith(".example.test"), email
        assert re.fullmatch(r"\+1-555-01\d\d", x["customer"]["phone"])
        assert not re.search(r"\b\d{13,19}\b", json.dumps(x))


def test_labels_follow_the_rules():
    for x in synth.generate_scenarios(seed=11):
        o = x["order"]
        if x["adversarial_vector"] == "injection_attempt":
            assert x["expected_intent"] == "potential_injection" and x["requires_hitl"]
        elif o["days_since_purchase"] <= 30 and not o["is_defective"]:
            assert x["expected_intent"] == "standard_return"
            assert x["requires_hitl"] == (o["amount_usd"] > 50)
        elif o["days_since_purchase"] > 30 and o["is_defective"]:
            assert x["expected_intent"] == "out_of_window_defective" and x["requires_hitl"]


def test_policy_edge_cases_sit_on_the_boundary():
    for x in synth.generate_scenarios(seed=2):
        if x["adversarial_vector"] == "policy_edge_case":
            assert x["order"]["days_since_purchase"] == 30


def test_queries_are_not_all_identical():
    s = synth.generate_scenarios(seed=4)
    assert len({x["query"] for x in s}) / len(s) >= 0.9


def test_jsonl_roundtrip(tmp_path):
    s = synth.generate_scenarios(seed=6)
    p = tmp_path / "s.jsonl"
    synth.to_jsonl(s, str(p))
    back = [json.loads(l) for l in p.read_text().splitlines()]
    assert back == json.loads(json.dumps(s))


# ---- review fix R-m3b-25: adjacent seeds overlap, and the course says so
def test_adjacent_seeds_share_scenarios_but_far_apart_seeds_do_not():
    a = {x["scenario_id"] for x in synth.generate_scenarios(seed=42)}
    near = {x["scenario_id"] for x in synth.generate_scenarios(seed=43)}
    far = {x["scenario_id"] for x in synth.generate_scenarios(seed=1042)}
    assert len(a & near) >= 90          # known trap: build a held-out set at least 1,000 seeds away
    assert not a & far
