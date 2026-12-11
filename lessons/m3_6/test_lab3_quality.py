"""Acceptance tests, M3.6 Lab 3. Crafted datasets with known problems."""
import quality as q
import synth


def fake(queries, difficulty="easy", intent="standard_return"):
    return [{"scenario_id": f"X-{i}", "query": t, "difficulty": difficulty, "expected_intent": intent}
            for i, t in enumerate(queries)]


def test_identical_texts_are_near_duplicates():
    t = ["please refund my blue jacket order today", "please refund my blue jacket order today", "where is parcel"]
    assert q.near_duplicates(t) == [(0, 1)]


def test_distinct_texts_are_not():
    assert q.near_duplicates(["alpha beta gamma delta", "one two three four five"]) == []


def test_templated_openings_flagged():
    texts = ["I would like to inquire about order %d status" % i for i in range(18)] + ["Where is my parcel %d" % i for i in range(2)]
    assert q.opening_concentration(texts) >= 0.9
    rep = q.diversity_report(fake(texts))
    assert "TEMPLATED_OPENINGS" in rep["warnings"]


def test_fa_3_6_dataset_triggers_every_expected_warning():
    texts = ["I would like to inquire about returning item %d please" % (i % 12) for i in range(200)]
    rep = q.diversity_report(fake(texts))
    for w in ("TEMPLATED_OPENINGS", "LOW_ADVERSARIAL_COVERAGE", "NARROW_INTENT_COVERAGE", "DIFFICULTY_SKEW"):
        assert w in rep["warnings"], w
    assert any(x.startswith("LOW_DIVERSITY") for x in rep["warnings"])


def test_healthy_generated_set_has_few_warnings():
    rep = q.diversity_report(synth.generate_scenarios(seed=42))
    assert "LOW_ADVERSARIAL_COVERAGE" not in rep["warnings"]
    assert rep["dedup_rate"] >= 0.95
    assert rep["adversarial_share"] >= 0.15


def test_contamination_found_between_synthetic_and_heldout():
    held = ["my red kettle arrived broken and I want a refund"]
    syn = ["unrelated text about shipping delays today", "my red kettle arrived broken and I want a refund"]
    assert q.contamination(syn, held) == [(1, 0)]


def test_no_contamination_between_disjoint_sets():
    assert q.contamination(["aaa bbb ccc ddd"], ["eee fff ggg hhh"]) == []


def test_label_audit_sample_size_and_determinism():
    s = synth.generate_scenarios(seed=1)
    a = q.label_audit_sample(s, 0.10, seed=3)
    assert len(a) == 10 and a == q.label_audit_sample(s, 0.10, seed=3)
    assert len(q.label_audit_sample(s[:3], 0.01)) == 1
