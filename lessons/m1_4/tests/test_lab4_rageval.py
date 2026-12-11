"""Lab 4 acceptance tests: RAG evaluation metrics, a harness, and a diagnosis map.

Contract: rag/rageval.py
  context_precision(retrieved_ids, relevant_ids) -> float    |retrieved & relevant| / |retrieved|; empty retrieved -> 0.0
  context_recall(retrieved_ids, relevant_ids) -> float       |retrieved & relevant| / |relevant|; empty relevant -> ValueError
  faithfulness(claims, supported_fn) -> float                share of claims supported_fn(claim) accepts; no claims -> None (undefined, not 0.0)
  evaluate(golden, retrieve_fn, answer_fn, support_fn, relevance_fn) -> dict
        golden items as in golden_sample.jsonl; only items with relevant_ids count toward precision and recall;
        retrieve_fn(question) -> list[id]; answer_fn(question, ids) -> {"text": str, "claims": list[str]};
        relevance_fn(question, text) -> float in [0,1].
        Returns {"context_precision","context_recall","faithfulness","answer_relevancy","n"} as means over scored items.
  diagnose(scores, threshold=0.7) -> list[Finding]            Finding(metric, layer, fix); one per metric below threshold
These are the course's simplified, ID-based definitions. RAGAS itself judges with an LLM and defines the metrics in its
own docs (https://docs.ragas.io); use it for the optional live run, not for these offline tests.
"""
import pytest

from rag.rageval import context_precision, context_recall, diagnose, evaluate, faithfulness


def test_precision_and_recall():
    assert context_precision(["a", "b", "c", "d"], ["a", "c", "z"]) == pytest.approx(0.5)
    assert context_recall(["a", "b", "c", "d"], ["a", "c", "z"]) == pytest.approx(2 / 3)
    assert context_precision([], ["a"]) == 0.0


def test_recall_needs_ground_truth():
    with pytest.raises(ValueError):
        context_recall(["a"], [])


def test_duplicates_do_not_inflate_scores():
    assert context_precision(["a", "a", "b"], ["a"]) == pytest.approx(0.5)
    assert context_recall(["a", "a"], ["a", "b"]) == pytest.approx(0.5)


def test_faithfulness_is_the_supported_share_and_undefined_for_no_claims():
    # R-M01-25: this test used to assert 0.0 for no claims, which scored every correct refusal as a failure.
    assert faithfulness(["x", "y", "z", "w"], lambda c: c in ("x", "y", "z")) == pytest.approx(0.75)
    assert faithfulness([], lambda c: True) is None


GOLDEN = [
    {"id": "1", "kind": "happy", "question": "q1", "relevant_ids": ["a", "b"]},
    {"id": "2", "kind": "happy", "question": "q2", "relevant_ids": ["c"]},
    {"id": "3", "kind": "adversarial", "question": "q3", "relevant_ids": [], "expect_refusal": True},
]


def test_evaluate_averages_over_scored_items_and_skips_unanswerable_ones_for_retrieval():
    retrieved = {"q1": ["a", "x"], "q2": ["c"], "q3": ["x"]}
    scores = evaluate(
        GOLDEN,
        retrieve_fn=lambda q: retrieved[q],
        answer_fn=lambda q, ids: {"text": "t", "claims": ["c1", "c2"]},
        support_fn=lambda c: c == "c1",
        relevance_fn=lambda q, t: 0.8,
    )
    assert scores["n"] == 3
    assert scores["context_precision"] == pytest.approx((0.5 + 1.0) / 2)
    assert scores["context_recall"] == pytest.approx((0.5 + 1.0) / 2)
    assert scores["faithfulness"] == pytest.approx(0.5)
    assert scores["answer_relevancy"] == pytest.approx(0.8)


def test_diagnose_maps_low_scores_to_the_layer_and_the_fix():
    # The FA-1.4 case: clean but incomplete retrieval, faithful generation.
    findings = diagnose({"context_precision": 0.91, "context_recall": 0.61, "faithfulness": 0.94, "answer_relevancy": 0.88})
    assert [f.metric for f in findings] == ["context_recall"]
    assert findings[0].layer == "retrieval"
    assert any(w in findings[0].fix.lower() for w in ("hybrid", "k", "rewrit"))


def test_diagnose_covers_every_metric_and_returns_nothing_when_healthy():
    low = diagnose({"context_precision": 0.2, "context_recall": 0.2, "faithfulness": 0.2, "answer_relevancy": 0.2})
    assert {(f.metric, f.layer) for f in low} == {
        ("context_precision", "retrieval"), ("context_recall", "retrieval"),
        ("faithfulness", "generation"), ("answer_relevancy", "generation")}
    assert diagnose({"context_precision": 0.9, "context_recall": 0.9, "faithfulness": 0.9, "answer_relevancy": 0.9}) == []


def test_a_correct_refusal_does_not_lower_faithfulness_and_counts_as_a_correct_refusal():
    gold = [{"id": "1", "kind": "happy", "question": "q1", "relevant_ids": ["a"]},
            {"id": "3", "kind": "adversarial", "question": "q3", "relevant_ids": [], "expect_refusal": True}]
    answers = {"q1": {"text": "t", "claims": ["c1"]}, "q3": {"text": "I don't have that information.", "claims": []}}
    s = evaluate(gold, lambda q: ["a"], lambda q, ids: answers[q], lambda c: True, lambda q, t: 1.0)
    assert s["faithfulness"] == 1.0
    assert s["refusal_accuracy"] == 1.0


def test_answering_an_unanswerable_question_and_refusing_an_answerable_one_are_both_wrong():
    gold = [{"id": "1", "kind": "happy", "question": "q1", "relevant_ids": ["a"]},
            {"id": "3", "kind": "adversarial", "question": "q3", "relevant_ids": [], "expect_refusal": True}]
    answers = {"q1": {"text": "no", "claims": []}, "q3": {"text": "yes", "claims": ["made up"]}}
    s = evaluate(gold, lambda q: ["a"], lambda q, ids: answers[q], lambda c: False, lambda q, t: 1.0)
    assert s["refusal_accuracy"] == 0.0 and s["faithfulness"] == 0.0


def test_nothing_scored_is_none_not_a_friendly_zero_and_diagnose_flags_it():
    s = evaluate([GOLDEN[2]], lambda q: ["x"], lambda q, ids: {"text": "no", "claims": []}, lambda c: True, lambda q, t: 1.0)
    assert s["faithfulness"] is None and s["context_precision"] is None
    assert "faithfulness" in {f.metric for f in diagnose(s)}


@pytest.mark.parametrize("bad", [float("nan"), 1.5, -0.1, "0.9", True, None])
def test_a_relevance_score_must_be_a_real_number_from_0_to_1(bad):
    with pytest.raises(ValueError):
        evaluate(GOLDEN[:1], lambda q: ["a"], lambda q, ids: {"text": "t", "claims": ["c"]}, lambda c: True, lambda q, t: bad)


def test_diagnose_treats_a_nan_score_as_unhealthy():
    assert "context_recall" in {f.metric for f in diagnose({"context_precision": 0.9, "context_recall": float("nan"),
                                                           "faithfulness": 0.9, "answer_relevancy": 0.9})}
