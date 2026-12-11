"""Lab 1 acceptance tests: BM25 + dense hybrid search with Reciprocal Rank Fusion and a re-ranker.

Contract: rag/hybrid.py
  bm25_rank(query, docs: dict[id, text]) -> list[id]      Okapi BM25 (k1=1.5, b=0.75); zero-score docs omitted
  rrf(rankings: list[list[id]], k=60) -> list[(id, score)] score = sum 1/(k + rank), rank starts at 1; sorted desc, ties by id
  hybrid_search(query, docs, dense_rank_fn, top_n=5) -> list[id]     fuses bm25_rank and dense_rank_fn(query)
  rerank(query, candidate_ids, score_fn, top_n) -> list[id]         score_fn(query, id) -> float; stable on ties
Reciprocal Rank Fusion: https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf (k=60 is the paper's constant).
"""
import pytest

from rag.hybrid import bm25_rank, hybrid_search, rerank, rrf

DOCS = {
    "sku": "Part SKU-44821 is the replacement carafe for the DripMaster 3 coffee maker.",
    "guide": "Our guide to choosing a coffee maker for your kitchen and your budget.",
    "returns": "Refund policy for kitchen appliances returned within 30 days.",
    "shipping": "Shipping times for appliances and kitchen equipment.",
}


def test_bm25_puts_the_exact_identifier_first_and_drops_non_matches():
    ranked = bm25_rank("SKU-44821", DOCS)
    assert ranked[0] == "sku"
    assert "shipping" not in ranked


def test_bm25_prefers_rarer_terms():
    ranked = bm25_rank("carafe kitchen", DOCS)
    assert ranked[0] == "sku"          # 'carafe' appears once in the corpus, 'kitchen' in three docs


def test_rrf_scores_are_exact():
    fused = dict(rrf([["a", "b", "c"], ["b", "a", "d"]]))
    assert fused["a"] == pytest.approx(1 / 61 + 1 / 62)
    assert fused["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert fused["c"] == pytest.approx(1 / 63)
    assert fused["d"] == pytest.approx(1 / 63)


def test_rrf_sorts_descending_and_breaks_ties_by_id():
    fused = rrf([["a", "b"], ["b", "a"]])
    assert [i for i, _ in fused] == ["a", "b"]


def test_rrf_rewards_agreement_over_a_single_high_rank():
    assert dict(rrf([["x", "shared"], ["y", "shared"]]))["shared"] == pytest.approx(2 / 62)


def test_hybrid_recovers_an_identifier_the_dense_ranker_misses():
    def dense(query):                       # a dense ranker that has never seen the SKU string
        return ["guide", "returns", "shipping", "sku"]

    ids = hybrid_search("SKU-44821 carafe", DOCS, dense, top_n=3)
    assert ids[0] == "sku" or "sku" in ids[:2]
    assert dense("SKU-44821 carafe").index("sku") == 3   # the dense ranker alone buries it


def test_hybrid_respects_top_n_and_has_no_duplicates():
    ids = hybrid_search("kitchen appliances", DOCS, lambda q: ["returns", "shipping", "guide", "sku"], top_n=2)
    assert len(ids) == 2 and len(set(ids)) == 2


def test_rerank_orders_by_the_scorer_keeps_ties_stable_and_cuts_to_top_n():
    scores = {"a": 0.1, "b": 0.9, "c": 0.9, "d": 0.5}
    out = rerank("q", ["a", "b", "c", "d"], lambda q, i: scores[i], top_n=3)
    assert out == ["b", "c", "d"]


def test_a_hyphenated_word_matches_its_unhyphenated_form_and_accents_are_kept():
    # R-M01-29: "interest free" did not find "interest-free", and "café" was cut to "caf".
    docs = {"p": "Interest-free installments are available.", "q": "Shipping times for appliances.",
            "c": "The café menu lists espresso."}
    assert bm25_rank("interest free", docs) == ["p"]
    assert bm25_rank("café", docs) == ["c"]
    assert bm25_rank("interest-free", docs)[0] == "p"


def test_a_repeated_id_inside_one_ranking_does_not_gain_score():
    ranked = [i for i, _ in rrf([["a", "a", "b"], ["b"]])]
    assert ranked[0] == "b"
