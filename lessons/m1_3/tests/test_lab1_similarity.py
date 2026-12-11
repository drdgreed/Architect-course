"""Lab 1 acceptance tests: cosine similarity and why vectors beat keyword overlap for paraphrases.

Contract: rag/similarity.py
  cosine(a, b) -> float                        raises ValueError for a zero vector
  top_k(query_vec, items, k) -> list[(id, score)]   items: list of (id, vec); sorted by score desc, ties by id
  keyword_score(query, text) -> int            number of distinct shared lowercase word tokens
"""
import json
import math
from pathlib import Path

import pytest

from rag.similarity import cosine, keyword_score, top_k

FIX = json.loads((Path(__file__).parent / "fixtures" / "vectors.json").read_text())
ITEMS = [(d["id"], d["vec"]) for d in FIX["docs"]]


def test_cosine_basics():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([1, 0], [-1, 0]) == pytest.approx(-1.0)
    assert cosine([3, 4], [6, 8]) == pytest.approx(1.0)       # length does not matter
    assert cosine([1, 2, 3], [4, 5, 6]) == pytest.approx(32 / (math.sqrt(14) * math.sqrt(77)))


def test_cosine_rejects_zero_vectors_and_length_mismatch():
    with pytest.raises(ValueError):
        cosine([0, 0], [1, 1])
    with pytest.raises(ValueError):
        cosine([1, 2], [1, 2, 3])


def test_top_k_orders_and_limits():
    hits = top_k(FIX["query"]["vec"], ITEMS, 2)
    assert [h[0] for h in hits][0] == "refund-policy"
    assert len(hits) == 2
    assert hits[0][1] >= hits[1][1]


def test_ties_break_by_id():
    hits = top_k([1, 0], [("b", [1, 0]), ("a", [1, 0])], 2)
    assert [h[0] for h in hits] == ["a", "b"]


def test_vectors_find_the_paraphrase_that_keywords_miss():
    q = FIX["query"]
    by_keyword = max(FIX["docs"], key=lambda d: keyword_score(q["text"], d["text"]))
    by_vector = top_k(q["vec"], ITEMS, 1)[0][0]
    assert by_keyword["id"] == "coffee-tips"      # shares the word "money", means something else
    assert by_vector == "refund-policy"


def test_keyword_score_counts_distinct_shared_words_case_insensitively():
    assert keyword_score("Money BACK back", "money-saving tips, back at it") == 2
