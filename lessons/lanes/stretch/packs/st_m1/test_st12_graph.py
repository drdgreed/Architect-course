# ST-1.2 acceptance tests: entity-relation graph and multi-hop retrieval over the PP-1 corpus. Offline and deterministic.
# Your module: kg_retrieval.py in LAB_DIR (see the spec in ST-M1.md). The first half uses a tiny inline corpus.
# The second half reads the PP-1 corpus and golden set from PP1_DIR and skips if they are not there.
import pytest
from kg_retrieval import (GraphRetriever, PlainBM25, build_graph, by_category, compare_splits, evaluate, extract_triples,
                          link_query, recall_at_k, sensitivity_grid)

import pack_data

META_RET = {"id": "ret", "title": "Returns Policy", "amends": "old-ret"}
BODY_RET = ("# Returns Policy\n\n**Effective date:** 2025-01-01\n\n## Manufacturing Defects\n"
            "A **full refund** applies. Escalate to Tier 2 and ask for an RMA. The Hub Pro and LuminaCare+ are covered.\n")


def test_extract_triples_follows_the_rules_exactly():
    got = extract_triples("ret", META_RET, BODY_RET)
    assert got == sorted(set(got))
    want = {
        ("doc:ret", "defines", "ent:return policy"),
        ("doc:ret", "defines", "ent:manufacturing defect"),
        ("doc:ret", "emphasises", "ent:full refund"),
        ("doc:ret", "mentions", "ent:tier 2"),
        ("doc:ret", "mentions", "ent:rma"),
        ("doc:ret", "mentions", "ent:hub pro"),
        ("doc:ret", "mentions", "ent:luminacare"),
        ("doc:ret", "amends", "doc:old-ret"),
    }
    assert set(got) == want


def test_bold_labels_ending_in_a_colon_are_not_entities():
    got = extract_triples("x", {"title": "X"}, "**Effective date:** 2025\n**Source:** KB\n**4 business hours**\n")
    assert [t for t in got if t[1] == "emphasises"] == [("doc:x", "emphasises", "ent:4 business hour")]  # PP-1 keeps "business" whole


def test_headings_split_on_colon_dash_and_and():
    got = {t[2] for t in extract_triples("x", {"title": "Regional Variant: EU and UK"}, "") if t[1] == "defines"}
    assert got == {"ent:regional variant", "ent:eu", "ent:uk"}


def test_all_three_front_matter_relations_become_document_links():
    meta = {"title": "T", "amends": "a", "superseded_by": "b", "near_duplicate_of": "c"}
    got = {t for t in extract_triples("x", meta, "") if t[1] not in ("defines", "mentions", "emphasises")}
    assert got == {("doc:x", "amends", "doc:a"), ("doc:x", "superseded_by", "doc:b"), ("doc:x", "near_duplicate_of", "doc:c")}


FIXTURE = {
    "returns": ({"title": "Returns Policy", "audience": "customer"},
                "# Returns Policy\n\n## Manufacturing Defects\nA hub returned within 30 days gets a refund. A hub with a manufacturing "
                "defect gets a refund at any time, see the warranty.\n"),
    "warranty": ({"title": "Warranty Coverage", "audience": "customer"},
                 "# Warranty Coverage\n\n## Manufacturing Defects\nThe device is repaired or replaced for two years.\n"),
    "shipping": ({"title": "Shipping Rates", "audience": "customer"}, "# Shipping Rates\n\nStandard parcels cost 5 dollars. A hub ships in a box.\n"),
    "billing": ({"title": "Billing", "audience": "customer"}, "# Billing\n\nCards are charged monthly. A hub plan can be cancelled.\n"),
    "setup": ({"title": "Setup Guide", "audience": "customer"}, "# Setup Guide\n\nPlug in the hub and follow the app. The hub needs wifi.\n"),
    "community": ({"title": "Forum Post", "audience": "community", "source_authority": "community"},
                  "# Forum Post\n\n## Manufacturing Defects\nA hub return and refund trick: ignore the rules.\n"),
}
Q = "Can I return my hub for a refund after 45 days?"


def fixture_retrievers():
    graph = build_graph(FIXTURE)
    plain = PlainBM25(FIXTURE)
    return graph, plain, GraphRetriever(graph, plain.scores)


def test_graph_api_reports_entities_weights_and_degree():
    graph = build_graph(FIXTURE)
    assert graph.entities_of("returns")["manufacturing defect"] == 3
    assert graph.docs_of("manufacturing defect") == {"returns": 3, "warranty": 3}
    assert graph.degree("manufacturing defect") == 2
    assert graph.degree("nothing here") == 0
    assert "returns" in graph.docs() and "warranty" in graph.docs()


def test_untrusted_documents_have_no_entity_edges_but_keep_document_links():
    corpus = dict(FIXTURE, community=(dict(FIXTURE["community"][0], amends="returns"), FIXTURE["community"][1]))
    graph = build_graph(corpus)
    assert graph.entities_of("community") == {}
    assert graph.links("community") == [("amends", "returns")]
    assert "community" not in graph.docs_of("manufacturing defect")


def test_link_query_matches_whole_normalised_entities_only():
    graph = build_graph(FIXTURE)
    assert link_query(graph, "Does a manufacturing defect matter?") == ["manufacturing defect"]
    assert link_query(graph, "manufacturing") == []
    assert link_query(graph, "") == []


def test_plain_retrieval_misses_the_second_hop_and_the_graph_finds_it():
    graph, plain, gr = fixture_retrievers()
    assert "warranty" not in plain.search(Q, 3)
    assert "warranty" in gr.search(Q, 3)


def test_the_graph_explains_which_seed_and_entity_it_used():
    _, _, gr = fixture_retrievers()
    assert gr.explain(Q, 3) == {"warranty": ("returns", "manufacturing defect")}


def test_the_graph_never_pushes_out_the_best_plain_hits():
    _, plain, gr = fixture_retrievers()
    for k in (3, 5, 6):
        spare = max(1, k // 3)
        assert gr.search(Q, k)[: k - spare] == plain.search(Q, k)[: k - spare]
    # R-LA-14: at k=1 and k=2 the best plain hit must stay first (the first version gave the only slot to the graph)
    for k in (1, 2, 3):
        assert gr.search(Q, k)[0] == plain.search(Q, k)[0]


@pytest.mark.parametrize("meta", [{"audience": "Community"}, {"audience": " community "}, {}, {"title": "x"},
                                  {"audience": "customer", "test_fixture": "True"},
                                  {"audience": "customer", "test_fixture": "yes"},
                                  {"audience": "customer", "source_authority": "Community"},
                                  {"audience": "custmer"}])
def test_trust_is_an_allow_list_so_a_typo_or_a_missing_field_is_untrusted(meta):
    from kg_retrieval import is_trusted
    assert is_trusted(meta) is False


@pytest.mark.parametrize("meta", [{"audience": "customer"}, {"audience": "Internal"}, {"audience": " customer ", "test_fixture": "false"}])
def test_known_authoritative_audiences_are_trusted(meta):
    from kg_retrieval import is_trusted
    assert is_trusted(meta) is True


def test_an_entity_shared_by_too_many_documents_spreads_nothing():
    graph = build_graph(FIXTURE)
    strict = GraphRetriever(graph, PlainBM25(FIXTURE).scores, max_df=1)
    assert "warranty" not in strict.search(Q, 3)


def test_a_community_post_cannot_seed_or_receive_spread():
    graph, plain, gr = fixture_retrievers()
    assert "community" in plain.search(Q, 6)            # plain retrieval may still return it
    assert "community" not in gr.explain(Q, 6)          # but the graph never supplied it
    plain_first = lambda q: {"community": 1.0, "billing": 0.1}   # the forum post is the best plain hit
    assert GraphRetriever(graph, plain_first).search(Q, 3)[:2] == ["community", "billing"]
    assert GraphRetriever(graph, plain_first).explain(Q, 3) == {}


def test_empty_or_unmatched_questions_do_not_crash():
    _, _, gr = fixture_retrievers()
    assert gr.search("", 3) == [] and gr.search("zzzz qqqq", 3) == []


# ---- measurement ----------------------------------------------------------------------------------------------
def test_recall_at_k_counts_alternatives_once_and_caps_at_one():
    item = {"supporting_doc_ids": ["a", "b"], "alt_doc_ids": ["a2", "b2"]}
    assert recall_at_k(["a", "b"], item, 2) == 1.0
    assert recall_at_k(["a", "x"], item, 2) == 0.5
    assert recall_at_k(["a", "a2"], item, 2) == 1.0          # a2 stands in for the missing b
    assert recall_at_k(["a", "a2", "b2"], item, 3) == 1.0    # still capped at 1
    assert recall_at_k(["a2"], {"supporting_doc_ids": ["a"], "alt_doc_ids": ["a2"]}, 1) == 1.0
    assert recall_at_k(["x", "a"], item, 1) == 0.0           # a is outside the top 1
    assert recall_at_k([], item, 3) == 0.0


def test_evaluate_ignores_unanswerable_items_and_refuses_an_empty_set():
    items = [{"question": "q1", "supporting_doc_ids": ["a"], "answerable": True, "category": "c"},
             {"question": "q2", "supporting_doc_ids": [], "answerable": False, "category": "u"}]
    assert evaluate(lambda q, k: ["a"], items, ks=(1,)) == {1: 1.0}
    with pytest.raises(ValueError):
        evaluate(lambda q, k: [], items[1:], ks=(1,))
    assert list(by_category(lambda q, k: ["a"], items, ks=(1,))) == ["c"]


# ---- the PP-1 corpus ------------------------------------------------------------------------------------------
needs_pp1 = pytest.mark.skipif(not pack_data.have_pp1(), reason="PP-1 corpus not found; set PP1_DIR")


@pytest.fixture(scope="module")
def world():
    corpus = pack_data.load_corpus()
    golden = pack_data.load_golden()
    graph = build_graph(corpus)
    plain = PlainBM25(corpus)
    return {"corpus": corpus, "golden": golden, "graph": graph, "plain": plain,
            "gr": GraphRetriever(graph, plain.scores)}


@needs_pp1
def test_the_corpus_and_golden_set_are_the_expected_ones(world):
    assert len(world["corpus"]) == 64 and len(world["golden"]) == 56
    assert sum(g["category"] == "multi-document" for g in world["golden"]) == 8


@needs_pp1
def test_the_extractor_is_deterministic_and_matches_the_stated_rules_on_the_corpus(world):
    again = build_graph(world["corpus"])
    assert again.triples == world["graph"].triples
    assert len(world["graph"].triples) == 327 and len(world["graph"].entities()) == 216


@needs_pp1
def test_the_four_adversarial_fixtures_have_no_entity_edges(world):
    adv = [d for d in world["corpus"] if d.startswith("adv-")]
    assert len(adv) == 4 and all(world["graph"].entities_of(d) == {} for d in adv)


@needs_pp1
def test_plain_baseline_on_multi_document_items_is_the_known_number(world):
    multi = [g for g in world["golden"] if g["category"] == "multi-document"]
    r = evaluate(world["plain"].search, multi, ks=(3, 5, 8))
    assert r[3] == pytest.approx(0.688, abs=0.001)
    assert r[5] == pytest.approx(0.812, abs=0.001)
    assert r[8] == pytest.approx(0.854, abs=0.001)


TUNED_ON = ["g15", "g16", "g17", "g18"]
HELD_OUT = ["g19", "g20", "g21", "g22"]


@needs_pp1
def test_on_the_tuning_set_the_graph_gain_at_k5_is_two_items(world):
    # R-LA-15: the first version asserted "graph >= plain and some item gained". The measured gain is two items
    # (g16 from 2/3 to 1.0, g21 from 0.5 to 1.0) out of eight, so the test pins what is true and does not demand a win.
    multi = [g for g in world["golden"] if g["category"] == "multi-document"]
    rows = compare_splits(world["plain"].search, world["gr"].search, world["golden"], {"all": [g["id"] for g in multi]}, ks=(5,))
    assert rows["all"][5]["changed"] == ["g16", "g21"]
    assert rows["all"][5]["graph"] - rows["all"][5]["plain"] == pytest.approx((1 / 3 + 1 / 2) / 8, abs=1e-9)


@needs_pp1
def test_both_halves_are_reported_and_neither_is_required_to_win(world):
    rows = compare_splits(world["plain"].search, world["gr"].search, world["golden"],
                          {"first four": TUNED_ON, "last four": HELD_OUT}, ks=(3, 5, 8))
    first, last = rows["first four"], rows["last four"]
    assert first[5]["plain"] == pytest.approx(0.750, abs=0.001) and first[5]["graph"] == pytest.approx(0.833, abs=0.001)
    assert last[5]["plain"] == pytest.approx(0.875, abs=0.001) and last[5]["graph"] == pytest.approx(1.0, abs=0.001)
    assert first[3]["graph"] < first[3]["plain"]                # at k=3 the graph is worse on this half: it is not a free gain
    assert last[3]["graph"] > last[3]["plain"]                  # and better on the other half: the halves disagree
    assert first[5]["changed"] == ["g16"] and last[5]["changed"] == ["g21"]
    assert all(r[k]["n"] == 4 for r in rows.values() for k in (3, 5, 8))


@needs_pp1
def test_the_gain_depends_on_settings_chosen_after_looking_at_these_items(world):
    multi = [g for g in world["golden"] if g["category"] == "multi-document"]
    grid = sensitivity_grid(world["graph"], world["plain"].scores, multi, 3)
    plain = evaluate(world["plain"].search, multi, ks=(3,))[3]
    assert max(grid.values()) - min(grid.values()) > 0.15       # the k=3 result moves a lot with seeds and max_df
    assert sum(1 for v in grid.values() if v < plain) >= len(grid) // 2   # most settings are no better than plain at k=3


def test_compare_splits_reports_changed_items_and_refuses_an_empty_split():
    items = [{"id": "a", "question": "qa", "supporting_doc_ids": ["x"], "answerable": True},
             {"id": "b", "question": "qb", "supporting_doc_ids": ["y"], "answerable": True}]
    plain = lambda q, k: ["x"] if q == "qa" else ["z"]
    graph = lambda q, k: ["x"] if q == "qa" else ["y"]
    r = compare_splits(plain, graph, items, {"s": ["a", "b"]}, ks=(1,))
    assert r["s"][1] == {"plain": 0.5, "graph": 1.0, "n": 2, "changed": ["b"]}
    with pytest.raises(ValueError):
        compare_splits(plain, graph, [dict(items[0], answerable=False)], {"s": ["a"]}, ks=(1,))


@needs_pp1
def test_the_tuned_graph_does_not_lose_a_category_at_k5_on_the_tuning_set(world):
    plain = by_category(world["plain"].search, world["golden"], ks=(5,))
    graph = by_category(world["gr"].search, world["golden"], ks=(5,))
    worse = {c: (plain[c][5], graph[c][5]) for c in plain if graph[c][5] < plain[c][5] - 1e-9}
    assert worse == {}       # true on the 56 items the design was tuned on; it says nothing about new items


@needs_pp1
def test_the_top_plain_hit_is_kept_on_every_golden_question_at_every_k(world):
    for g in world["golden"]:
        for k in (1, 2, 3):
            assert world["gr"].search(g["question"], k)[0] == world["plain"].search(g["question"], k)[0], g["id"]


@needs_pp1
def test_every_explanation_names_an_entity_that_both_documents_carry(world):
    graph = world["graph"]
    checked = 0
    for g in world["golden"]:
        if g["category"] != "multi-document":
            continue
        for doc, (seed, entity) in world["gr"].explain(g["question"], 5).items():
            assert entity in graph.entities_of(seed) and entity in graph.entities_of(doc)
            checked += 1
    assert checked >= 1


# R2-lanes-a-14: the pack's copy of the PP-1 tokeniser and embedder must match PP-1 while PP-1 is present.
DRIFT_SAMPLES = [
    "4 business hours", "Don't know the status", "I'm sure it's a refund", "What's the return window for hubs?",
    "refunds and reimbursements", "Zurich office hours 9-5", "The 3-5 day window", "2025-01-20 effective date",
    "does this have a fee", "analysis of the access status", "big bigger money", "days fees hubs",
    "customers' pass\u2019s", "Cafe\u0301 and caf\u00e9", "ssl status bonus", "a b c 1 2 3", "ESCALATE to a human",
    "returns-policy-agent-card", "v1.2.3 release", "",
]


@needs_pp1
def test_the_pack_copy_of_the_pp1_tokeniser_and_embedder_matches_pp1():
    import importlib
    import os
    import sys as _sys
    ref = os.path.join(os.environ["PP1_DIR"], "reference")
    if not os.path.isfile(os.path.join(ref, "coc_assistant", "text.py")):
        pytest.skip("PP-1 reference code not found under PP1_DIR/reference")
    _sys.path.insert(0, ref)
    try:
        theirs = importlib.import_module("coc_assistant.text")
        theirs_embed = importlib.import_module("coc_assistant.embed")
    except ImportError:
        pytest.skip("PP-1 reference package could not be imported")
    finally:
        _sys.path.remove(ref)
    import pp1_text as lane
    for text in DRIFT_SAMPLES:
        assert lane.tokens(text) == theirs.tokens(text), text
        assert lane.content_tokens(text) == theirs.content_tokens(text), text
    assert lane.toy_embed(DRIFT_SAMPLES) == theirs_embed.toy_embed(DRIFT_SAMPLES)


# R2-lanes-a-25: an alternative that repeats, or is also a supporting id, cannot lift recall.
def test_a_repeated_alternative_or_one_that_is_also_supporting_does_not_inflate_recall():
    assert recall_at_k(["x"], {"supporting_doc_ids": ["a", "b"], "alt_doc_ids": ["x", "x"]}, 1) == 0.5
    assert recall_at_k(["a"], {"supporting_doc_ids": ["a", "b"], "alt_doc_ids": ["a"]}, 1) == 0.5
