"""Retrieval: hybrid fusion, re-ranking, query rewriting, and the relevance signal the refusal gate uses."""
from coc_assistant.retrieval import Retriever, bm25_rank, rrf


def top(retriever, q, k=3):
    return [(h.chunk.source, h.chunk.section) for h in retriever.search(q, k=k)]


def test_bm25_finds_an_exact_identifier():
    docs = {"a": "power adapter LH-2200-B for the hub", "b": "wall mount bracket", "c": "hub power and hub setup"}
    assert bm25_rank("LH-2200-B", docs)[0] == "a"
    assert "b" not in bm25_rank("LH-2200-B", docs)           # no match, no score


def test_rrf_rewards_agreement_and_breaks_ties_by_id():
    fused = rrf([["a", "b", "c"], ["b", "a", "d"]])
    assert [i for i, _ in fused][:2] == ["a", "b"]          # a and b lead; equal score, id order
    assert {i for i, _ in fused} == {"a", "b", "c", "d"}


def test_dense_side_rescues_a_synonym_query(retriever):
    # "reimbursement" never appears in the corpus; only the embedder's synonym fold connects it to refunds.
    assert top(retriever, "How many business days until my reimbursement arrives?", k=2)[0] == ("returns.md", "Refund Timing")


def test_lexical_side_rescues_an_exact_sku(retriever):
    hit = retriever.search("LH-3100-C", k=1)[0]
    assert hit.chunk.source == "parts.csv" and "bracket" in hit.chunk.text


def test_questions_land_on_the_right_section(retriever):
    cases = {
        "Can I return an opened device?": ("returns.md", "Opened Devices"),
        "How long is the warranty?": ("warranty.html", "Coverage Period"),
        "Is water damage covered?": ("warranty.html", "Exclusions"),
    }
    for q, want in cases.items():
        assert top(retriever, q, k=2)[0] == want, q


def test_k_is_respected_and_scores_are_sorted(retriever):
    hits = retriever.search("refund", k=2)
    assert len(hits) == 2 and hits[0].score >= hits[1].score


def test_injected_reranker_decides_the_final_order(index):
    plain = Retriever(index).search("returns refund", k=3)
    flipped = Retriever(index, rerank_fn=lambda q, c: -len(c.text)).search("returns refund", k=3)
    assert [h.chunk.chunk_id for h in flipped] != [h.chunk.chunk_id for h in plain]
    sizes = [len(h.chunk.text) for h in flipped]
    assert sizes == sorted(sizes)                           # shortest first under that score


def test_query_rewrite_adds_candidates(index):
    q = "Can I send it back?"
    base = Retriever(index).search(q, k=3)
    rewritten = Retriever(index, rewrite_fn=lambda s: ["return refund within 30 days"]).search(q, k=3)
    assert rewritten[0].chunk.section == "Return Window"
    assert rewritten[0].relevance > (max(h.relevance for h in base) if base else 0)


def test_relevance_is_high_for_in_scope_and_zero_for_off_topic(retriever):
    assert retriever.search("What is the return window?", k=1)[0].relevance >= 0.5
    off = retriever.search("What is the weather in Paris today?", k=3)
    assert all(h.relevance < 0.25 for h in off)


def test_empty_or_blank_query_returns_nothing(retriever):
    assert retriever.search("", k=3) == [] and retriever.search("   ", k=3) == []


# --- each stage must earn its place: queries only one stage can answer ------------------------------------------------
# The shared toy embedder also matches exact identifiers, so these tests use their own embedders to take one stage away.

def _build(docs, embed_fn):
    from coc_assistant.index import Index
    return Index.build(docs, embed_fn)


def _blind_embed(texts):
    """An embedder that knows nothing: every vector is zero, so the dense stage can contribute nothing."""
    return [[0.0] * 8 for _ in texts]


CONCEPTS = {"refund": 0, "payback": 0, "timing": 1, "duration": 1, "return": 2, "window": 3}


def _concept_embed(texts):
    """Maps a few words to shared dimensions, so 'payback duration' sits next to 'refund timing' and shares no word."""
    out = []
    for t in texts:
        vec = [0.0] * 4
        for raw in t.lower().replace(".", " ").split():
            w = raw.strip(",:;?!()$")
            w = w[:-1] if w.endswith("s") else w
            if w in CONCEPTS:
                vec[CONCEPTS[w]] += 1.0
        out.append(vec)
    return out


def test_lexical_stage_alone_finds_an_exact_sku_when_the_embedder_is_blind(docs):
    hits = Retriever(_build(docs, _blind_embed)).search("LH-3100-C", k=1)
    assert hits and hits[0].chunk.source == "parts.csv" and "bracket" in hits[0].chunk.text   # fails without BM25


def test_dense_stage_alone_finds_a_query_that_shares_no_word_with_the_text(docs):
    q = "payback duration"
    index = _build(docs, _concept_embed)
    assert bm25_rank(q, {c.chunk_id: c.section + ". " + c.text for c in index.chunks}) == []   # no lexical route exists
    hits = Retriever(index).search(q, k=2)
    assert hits and (hits[0].chunk.source, hits[0].chunk.section) == ("returns.md", "Refund Timing")   # fails without dense


def test_fusion_uses_both_stages_when_each_supplies_a_different_answer(docs):
    # "LH-3100-C payback duration": the SKU is found only by BM25, the refund section only by the dense stage.
    index = _build(docs, _concept_embed)
    found = {(h.chunk.source, h.chunk.section) for h in Retriever(index, pool=10).search("LH-3100-C payback duration", k=6)}
    assert ("parts.csv", "LH-3100-C") in found and ("returns.md", "Refund Timing") in found


# --- review fixes: text normalisation and retrieval quirks ---------------------------------------------------------

def test_short_plurals_stem_like_their_singulars():
    from coc_assistant.text import coverage, stem, tokens
    for plural, single in (("days", "day"), ("hubs", "hub"), ("fees", "fee"), ("cars", "car"), ("uses", "use")):
        assert stem(plural) == stem(single), plural
    assert stem("business") == "business" and stem("status") == "status" and stem("does") == "does"
    assert coverage("a day", "within 30 days") == 1.0
    assert tokens("30 days") == ["30", "day"]


def test_contractions_and_accents_do_not_leave_stray_letters():
    from coc_assistant.text import content_tokens
    assert content_tokens("I'm sure I've lost the box. What\u2019s the fee?") == ["sure", "lost", "box", "fee"]
    assert content_tokens("Does Lumina ship to Z\u00fcrich?") == ["lumina", "ship", "zurich"]


def test_bm25_ignores_stop_words_in_the_query():
    docs = {"a": "what is the how of the hub", "b": "returns within 30 days"}
    assert bm25_rank("what is the how", docs) == []           # nothing left to rank by; stop words are not evidence
    assert bm25_rank("the returns", docs) == ["b"]


def test_fusion_rank_counts_in_the_final_order(retriever):
    hits = retriever.search("Can I return an opened device?", k=3)
    assert (hits[0].chunk.source, hits[0].chunk.section) == ("returns.md", "Opened Devices")


def test_the_golden_factory_reset_question_finds_the_faq_among_the_top_two_on_the_real_corpus():
    from conftest import PROJECT
    from coc_assistant.documents import load_documents
    from coc_assistant.index import Index
    corpus = PROJECT / "data" / "corpus"
    if not corpus.is_dir():
        import pytest
        pytest.skip("data/corpus is missing")
    try:
        from coc_assistant.embed import toy_embed
    except ImportError:
        from conftest import toy_embed
    top = Retriever(Index.build(load_documents(corpus).docs, toy_embed)).search("How do I factory reset a hub?", k=2)
    assert "faq" in [h.chunk.doc_id for h in top]
