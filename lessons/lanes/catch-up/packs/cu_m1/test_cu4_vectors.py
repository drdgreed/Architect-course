"""CU-1.4 acceptance tests: vectors, cosine, top-k, sections and windows, search on a tiny corpus. Offline."""
import math
import os

import pytest

from pipeline_given import build_index, ingest, retrieve
from toy_embed import toy_embed
from vec import cosine, dot, norm, split_sections, top_k, windows

CORPUS = os.path.join(os.environ["CU_DATA_DIR"], "mini_corpus")


def test_dot_and_norm_by_hand():
    assert dot([1, 2, 3], [4, 5, 6]) == 32
    assert norm([3, 4]) == 5.0


def test_dot_rejects_mismatched_lengths():
    with pytest.raises(ValueError):
        dot([1, 2], [1, 2, 3])


def test_cosine_of_same_direction_is_one_even_at_different_lengths():
    assert cosine([3, 4], [6, 8]) == pytest.approx(1.0)
    assert dot([3, 4], [6, 8]) != pytest.approx(1.0)  # why you divide by the lengths


def test_cosine_of_perpendicular_is_zero_and_opposite_is_minus_one():
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([1, 2], [-1, -2]) == pytest.approx(-1.0)


def test_cosine_known_value():
    assert cosine([1, 1], [1, 0]) == pytest.approx(1 / math.sqrt(2))


def test_cosine_refuses_a_zero_vector_and_a_length_mismatch():
    with pytest.raises(ValueError):
        cosine([0, 0], [1, 1])
    with pytest.raises(ValueError):
        cosine([1], [1, 1])


ITEMS = [("b", [1, 0]), ("a", [1, 0]), ("c", [0, 1]), ("d", [1, 1])]


def test_top_k_orders_by_score_then_id():
    assert [i for i, _ in top_k([1, 0], ITEMS, 4)] == ["a", "b", "d", "c"]


def test_top_k_cuts_to_k_and_handles_k_larger_than_the_list():
    assert len(top_k([1, 0], ITEMS, 2)) == 2
    assert len(top_k([1, 0], ITEMS, 10)) == 4


def test_top_k_returns_scores_with_the_ids():
    (best, score), = top_k([0, 1], ITEMS, 1)
    assert best == "c" and score == pytest.approx(1.0)


DOC = "# Title\nIntro line.\n\n## One\nFirst body.\nMore.\n\n## Two\nSecond body.\n"


def test_split_sections_by_heading_and_drops_the_title_line():
    assert split_sections(DOC) == [("", "Intro line."), ("One", "First body.\nMore."), ("Two", "Second body.")]


def test_split_sections_omits_empty_bodies():
    assert split_sections("## A\n\n## B\ntext\n") == [("B", "text")]


def test_split_sections_text_without_headings_is_one_section_with_empty_heading():
    assert split_sections("just text") == [("", "just text")]


def test_windows_with_overlap_exact():
    assert windows("abcdefghij", 4, 1) == ["abcd", "defg", "ghij"]


def test_windows_last_window_may_be_short_and_no_empty_tail():
    assert windows("abcdefghijk", 4, 1) == ["abcd", "defg", "ghij", "jk"]
    assert windows("abcd", 4, 1) == ["abcd"]


def test_windows_without_overlap_tiles_the_text():
    assert "".join(windows("abcdefghij", 3, 0)) == "abcdefghij"


def test_windows_validates_its_arguments():
    for size, overlap in [(4, 4), (4, -1), (0, 0)]:
        with pytest.raises(ValueError):
            windows("abc", size, overlap)


def test_every_window_is_at_most_size():
    assert all(len(w) <= 7 for w in windows("x" * 50, 7, 2))


def test_toy_embedder_finds_a_paraphrase_a_keyword_count_would_miss():
    # The toy embedder's SYNONYMS table maps "money" and "back" to "refund", so this paraphrase is a table
    # lookup, not semantic understanding. A real embedding model has to earn the same result.
    docs = ingest(CORPUS)
    index = build_index(docs, toy_embed)
    hits = retrieve(index, "How do I get my money back?", toy_embed, k=1)
    assert (hits[0]["source"], hits[0]["section"]) == ("returns.md", "Window")


def test_search_with_your_own_cosine_and_top_k_matches_the_given_retriever():
    docs = ingest(CORPUS)
    index = build_index(docs, toy_embed)
    q = "Can I pay in installments?"
    mine = top_k(toy_embed([q])[0], [(i, e["vec"]) for i, e in enumerate(index)], 2)
    given = retrieve(index, q, toy_embed, k=2)
    assert [index[i]["chunk"]["section"] for i, _ in mine] == [h["section"] for h in given]
    assert given[0]["section"] == "Installments"


# R2-lanes-a-27: a negative k is an error, not "all but the last".
@pytest.mark.parametrize("k", [-1, True, 1.5])
def test_top_k_and_retrieve_refuse_a_bad_k(k):
    with pytest.raises(ValueError):
        top_k([1, 0], ITEMS, k)
    with pytest.raises(ValueError):
        retrieve([], "q", toy_embed, k=k)
