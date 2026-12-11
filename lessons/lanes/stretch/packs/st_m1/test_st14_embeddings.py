# ST-1.4 acceptance tests: comparing the offline toy embedder with an optional hosted embedder. Fully offline:
# the hosted service is a fake transport, and no test needs a key. Your modules: embed_compare.py (and, if you
# write one, live_compare.py) in LAB_DIR. The optional live step is never part of these tests.
import json
import math
import re
import socket

import pack_data
import pytest
from embed_compare import (DEFAULT_BASE_URL, BATCH_SIZE, EmbeddingError, SpendCapExceeded, VoyageEmbedder, compare, config_from_env,
                           cosine, doc_text, estimate_tokens, evaluate_embedder, golden_items, is_normalised, plan_live_run)
from pp1_text import toy_embed

import os
HERE = os.path.dirname(os.path.abspath(__file__))
needs_pp1 = pytest.mark.skipif(not pack_data.have_pp1(), reason="PP-1 corpus not found; set PP1_DIR")


def unit(vec):
    n = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / n for x in vec]


class FakeTransport:
    """Stands in for the HTTP call. Returns unit vectors from the toy embedder, reports tokens, records requests."""

    def __init__(self, status=200, shuffle=False, drop=0, tokens_per_text=10):
        self.requests, self.status, self.shuffle, self.drop, self.tpt = [], status, shuffle, drop, tokens_per_text

    def __call__(self, method, url, headers, body):
        self.requests.append({"method": method, "url": url, "headers": headers, "body": body})
        texts = body["input"]
        data = [{"index": i, "embedding": unit(v)} for i, v in enumerate(toy_embed(texts))]
        if self.shuffle:
            data.reverse()
        if self.drop:
            data = data[: -self.drop]
        return self.status, {"data": data, "usage": {"total_tokens": self.tpt * len(texts)}}


def embedder(**kw):
    t = kw.pop("transport", None) or FakeTransport()
    return VoyageEmbedder("some-model", "test-key", t, **kw), t


# ---- the hosted embedder, with a fake transport ---------------------------------------------------------------
def test_request_shape_endpoint_header_and_input_type():
    e, t = embedder()
    e.embed_documents(["a doc"])
    e.embed_queries(["a query"])
    d, q = t.requests
    assert d["url"] == "https://ai.mongodb.com/v1/embeddings" == DEFAULT_BASE_URL + "/embeddings" and d["method"] == "POST"
    assert d["headers"]["Authorization"] == "Bearer test-key"
    assert d["body"] == {"input": ["a doc"], "model": "some-model", "input_type": "document"}
    assert q["body"]["input_type"] == "query"


@pytest.mark.parametrize("bad", [None, "", "passage", "QUERY"])
def test_input_type_is_required_and_checked(bad):
    e, t = embedder()
    with pytest.raises(ValueError):
        e.embed(["x"], bad)
    assert t.requests == []


def test_a_custom_base_url_is_used_without_a_double_slash():
    e, t = embedder(base_url="https://example.invalid/v1/")
    e.embed_queries(["x"])
    assert t.requests[0]["url"] == "https://example.invalid/v1/embeddings"


def test_long_inputs_are_sent_in_batches_and_come_back_in_order():
    n = 2 * BATCH_SIZE + 5
    texts = ["word%d" % i for i in range(n)]
    e, t = embedder()
    out = e.embed_documents(texts)
    assert len(t.requests) == 3 and e.calls == 3 and len(out) == n
    assert out[7] == unit(toy_embed([texts[7]])[0])


def test_embeddings_are_matched_to_inputs_by_index_not_arrival_order():
    e, _ = embedder(transport=FakeTransport(shuffle=True))
    out = e.embed_documents(["refund policy", "shipping to Canada"])
    assert out[0] == unit(toy_embed(["refund policy"])[0]) and out[1] == unit(toy_embed(["shipping to Canada"])[0])


def test_an_error_status_or_a_short_reply_raises_instead_of_returning_partial_data():
    with pytest.raises(EmbeddingError):
        embedder(transport=FakeTransport(status=429))[0].embed_queries(["x"])
    with pytest.raises(EmbeddingError):
        embedder(transport=FakeTransport(drop=1))[0].embed_queries(["a", "b"])


def test_tokens_are_counted_from_the_usage_field_and_cost_needs_a_price():
    e, _ = embedder(price_usd_per_mtok=2.0)
    e.embed_documents(["a", "b", "c"])
    assert e.tokens == 30 and e.spent_usd == pytest.approx(30 * 2.0 / 1e6)
    assert embedder()[0].spent_usd is None


def test_a_cap_stops_the_run_before_the_call_that_would_break_it():
    t = FakeTransport()
    e = VoyageEmbedder("m", "k", t, price_usd_per_mtok=1000.0, cap_usd=0.0001)
    with pytest.raises(SpendCapExceeded):
        e.embed_documents(["x" * 600])
    assert t.requests == []


def test_a_cap_without_a_price_is_refused_at_construction():
    with pytest.raises(ValueError):
        VoyageEmbedder("m", "k", FakeTransport(), cap_usd=1.0)
    with pytest.raises(ValueError):
        VoyageEmbedder("", "k", FakeTransport())


def test_no_socket_is_opened_when_the_transport_is_a_fake(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network used")
    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    e, _ = embedder()
    assert len(e.embed_queries(["x", "y"])) == 2


# ---- settings, the plan and the spend cap ---------------------------------------------------------------------
FULL = {"VOYAGE_API_KEY": "k", "VOYAGE_MODEL": "m", "VOYAGE_PRICE_USD_PER_MTOK": "1.0"}


def test_config_lists_everything_that_is_missing_and_never_assumes_a_price_or_model():
    cfg = config_from_env({})
    assert cfg["base_url"] == DEFAULT_BASE_URL and cfg["api_key"] is None and cfg["model"] is None
    assert sorted(m.split(" ")[0] for m in cfg["missing"]) == ["VOYAGE_API_KEY", "VOYAGE_MODEL", "VOYAGE_PRICE_USD_PER_MTOK"]
    assert config_from_env(FULL)["missing"] == []


def test_the_key_variable_name_is_configurable_and_the_key_is_read_from_that_variable_only():
    cfg = config_from_env({"VOYAGE_KEY_ENV": "ATLAS_KEY", "ATLAS_KEY": "abc", "VOYAGE_MODEL": "m", "VOYAGE_PRICE_USD_PER_MTOK": "1"})
    assert cfg["api_key"] == "abc" and cfg["missing"] == []
    other = config_from_env({"VOYAGE_KEY_ENV": "ATLAS_KEY", "VOYAGE_API_KEY": "abc", "VOYAGE_MODEL": "m", "VOYAGE_PRICE_USD_PER_MTOK": "1"})
    assert other["api_key"] is None and "ATLAS_KEY is not set" in other["missing"]


@pytest.mark.parametrize("raw", ["free", "-1", "1,5"])
def test_a_bad_price_is_reported_not_guessed(raw):
    cfg = config_from_env(dict(FULL, VOYAGE_PRICE_USD_PER_MTOK=raw))
    assert cfg["price_usd_per_mtok"] is None and any("PRICE" in m for m in cfg["missing"])


def test_base_url_override_has_its_trailing_slash_removed():
    assert config_from_env(dict(FULL, VOYAGE_BASE_URL="https://h.invalid/v1/"))["base_url"] == "https://h.invalid/v1"


def test_the_plan_refuses_without_a_price_and_when_the_worst_case_is_over_the_cap():
    docs, queries = ["d" * 3000] * 10, ["q" * 90] * 5
    assert plan_live_run(docs, queries, config_from_env({}), 1.0)["ok"] is False
    p = plan_live_run(docs, queries, config_from_env(FULL), 1.0)
    assert p["ok"] is True and p["est_tokens"] == estimate_tokens(docs) + estimate_tokens(queries)
    assert p["est_cost_usd"] == pytest.approx(p["est_tokens"] * 2 * 1.0 / 1e6) and p["calls"] == 1 + 1
    tight = plan_live_run(docs, queries, config_from_env(FULL), 0.0000001)
    assert tight["ok"] is False and any("cap" in r for r in tight["reasons"])


def test_token_estimate_leans_high_for_ordinary_english():
    text = "Hold the recessed reset button on the bottom for 10 seconds until the LED flashes red three times."
    assert estimate_tokens([text]) >= len(text.split())


def test_normalisation_check_and_cosine_equal_dot_for_unit_vectors():
    assert not is_normalised(toy_embed(["refund policy for late orders"])[0])
    a, b = unit(toy_embed(["refund policy"])[0]), unit(toy_embed(["refund window"])[0])
    assert is_normalised(a) and is_normalised(b)
    assert cosine(a, b) == pytest.approx(sum(x * y for x, y in zip(a, b)))


# ---- measuring and comparing ------------------------------------------------------------------------------------
def onehot_embed(vocab):
    def f(texts):
        return [[1.0 if w in t.lower().split() else 0.0 for w in vocab] for t in texts]
    return f


def test_evaluate_embedder_ranks_documents_and_reports_success_and_mrr():
    corpus = {"d1": "alpha", "d2": "bravo", "d3": "charlie"}
    items = [{"id": "i1", "question": "alpha", "relevant_doc_ids": ["d1"]},
             {"id": "i2", "question": "bravo alpha", "relevant_doc_ids": ["d1"]},
             {"id": "i3", "question": "delta", "relevant_doc_ids": ["d3"]}]
    f = onehot_embed(["alpha", "bravo", "charlie", "delta"])
    r = evaluate_embedder(f, f, corpus, items, ks=(1, 2))
    assert r["ranks"]["i1"] == 1 and r["ranks"]["i3"] is not None
    assert r["success@1"] == pytest.approx(2 / 3, abs=1e-9)   # i1 and i2 rank d1 first (a tie goes to the lower id); i3 does not
    assert 0 < r["mrr"] <= 1 and r["n"] == 3


def test_documents_and_queries_go_through_their_own_functions():
    seen = {"docs": [], "queries": []}

    def docs(t):
        seen["docs"].append(list(t))
        return toy_embed(t)

    def queries(t):
        seen["queries"].append(list(t))
        return toy_embed(t)

    evaluate_embedder(docs, queries, {"a": "refund policy", "b": "shipping"}, [{"id": "i", "question": "refund", "relevant_doc_ids": ["a"]}])
    assert seen == {"docs": [["refund policy", "shipping"]], "queries": [["refund"]]}


def test_compare_counts_wins_ties_and_treats_a_missing_rank_as_worst():
    a = {"ranks": {"x": 1, "y": None, "z": 3}, "mrr": 0.5, "success@1": 0.33}
    b = {"ranks": {"x": 1, "y": 2, "z": 5}, "mrr": 0.4, "success@1": 0.33}
    c = compare(a, b)
    assert c["wins"] == {"a": 1, "b": 1, "tie": 1}
    assert c["deltas"]["mrr"] == pytest.approx(-0.1)


def test_comparing_an_embedder_with_itself_shows_no_difference():
    corpus = {"a": "refund policy", "b": "shipping rates"}
    items = [{"id": "i", "question": "refund", "relevant_doc_ids": ["a"]}]
    r = evaluate_embedder(toy_embed, toy_embed, corpus, items)
    c = compare(r, r)
    assert c["wins"] == {"a": 0, "b": 0, "tie": 1} and all(v == 0 for v in c["deltas"].values())


# ---- on the PP-1 corpus -----------------------------------------------------------------------------------------
SYN = {"gadget": "hub", "unwrapped": "opened", "charge": "restocking fee", "sending": "return", "controller": "hub",
       "scratch": "factory reset", "broadband": "internet local", "lights": "automations", "courier": "expedited shipping",
       "quicker": "expedited", "speakers": "voice assistant", "spoken": "voice", "sue": "legal", "threatening": "legal",
       "responding": "reset"}


def paraphrase_aware(texts):
    """A fake stand-in for a semantic model: the toy embedder plus a small synonym table."""
    out = []
    for t in texts:
        ws = re.findall(r"[A-Za-z0-9]+", t.lower())
        out.append(" ".join(ws + [SYN[w] for w in ws if w in SYN]))
    return toy_embed(out)


@pytest.fixture(scope="module")
def world():
    loaded = pack_data.load_corpus()
    corpus = {doc_id: doc_text(*pair) for doc_id, pair in loaded.items()}
    with open(os.path.join(HERE, "data", "paraphrase_probe.jsonl")) as f:
        probe = [json.loads(line) for line in f if line.strip()]
    return {"corpus": corpus, "golden": golden_items(pack_data.load_golden()), "probe": probe}


@needs_pp1
def test_golden_items_are_the_answerable_single_fact_and_multi_document_ones(world):
    assert len(world["golden"]) == 22
    g01 = next(g for g in world["golden"] if g["id"] == "g01")
    assert g01["relevant_doc_ids"] == ["returns-policy", "returns-policy-agent-card"]


@needs_pp1
def test_toy_embedder_baseline_on_the_golden_items_is_the_known_number(world):
    r = evaluate_embedder(toy_embed, toy_embed, world["corpus"], world["golden"], ks=(1, 3, 5))
    assert r["success@1"] == pytest.approx(0.545, abs=0.001)
    assert r["success@3"] == pytest.approx(0.864, abs=0.001)
    assert r["success@5"] == pytest.approx(0.955, abs=0.001)
    assert r["mrr"] == pytest.approx(0.704, abs=0.001)


@needs_pp1
def test_the_toy_embedder_fails_the_paraphrase_probe_completely(world):
    r = evaluate_embedder(toy_embed, toy_embed, world["corpus"], world["probe"], ks=(1, 3, 5))
    assert r["success@3"] == 0.0 and r["mrr"] < 0.15


@needs_pp1
def test_the_harness_sees_a_paraphrase_aware_embedder_win_on_the_probe_and_lose_a_little_on_golden(world):
    toy_p = evaluate_embedder(toy_embed, toy_embed, world["corpus"], world["probe"], ks=(1, 3))
    fake_p = evaluate_embedder(paraphrase_aware, paraphrase_aware, world["corpus"], world["probe"], ks=(1, 3))
    c = compare(toy_p, fake_p)
    assert c["wins"]["b"] >= 5 and c["deltas"]["success@3"] >= 0.6
    toy_g = evaluate_embedder(toy_embed, toy_embed, world["corpus"], world["golden"], ks=(3, 5))
    fake_g = evaluate_embedder(paraphrase_aware, paraphrase_aware, world["corpus"], world["golden"], ks=(3, 5))
    assert compare(toy_g, fake_g)["deltas"]["success@5"] < 0      # tuned to the probe, slightly worse on real questions


@needs_pp1
def test_estimated_worst_case_for_the_live_step_fits_the_suggested_cap(world):
    # 1.0 dollars per million tokens is a placeholder price for this test only, not a vendor figure.
    plan = plan_live_run(list(world["corpus"].values()), [g["question"] for g in world["golden"]],
                         config_from_env(dict(FULL)), 0.25)
    assert plan["ok"] is True and plan["est_cost_usd"] < 0.25 and plan["calls"] == 3


# ---- R-LA-17, R-LA-18, R-LA-37: numbers from outside are checked, missing usage still counts, urls need https ----------
@pytest.mark.parametrize("cap", [float("nan"), float("inf"), 0, -1.0, True, "1"])
def test_a_cap_that_is_not_a_finite_amount_above_zero_is_refused_everywhere(cap):
    with pytest.raises(ValueError):
        plan_live_run(["d" * 3000], ["q"], config_from_env(FULL), cap)
    with pytest.raises(ValueError):
        VoyageEmbedder("m", "k", FakeTransport(), price_usd_per_mtok=1.0, cap_usd=cap)


def test_a_huge_corpus_with_a_nan_cap_is_not_ok_it_is_an_error():
    # The first version returned ok=True here because est_cost > nan is False.
    big = dict(FULL, VOYAGE_PRICE_USD_PER_MTOK="1000")
    with pytest.raises(ValueError):
        plan_live_run(["d" * 3_000_000], ["q"], config_from_env(big), float("nan"))


@pytest.mark.parametrize("raw", ["nan", "inf", "-1", "1e999"])
def test_a_price_that_is_not_finite_is_reported_as_missing(raw):
    cfg = config_from_env(dict(FULL, VOYAGE_PRICE_USD_PER_MTOK=raw))
    assert cfg["price_usd_per_mtok"] is None and any("PRICE" in m for m in cfg["missing"])


class NoUsageTransport(FakeTransport):
    def __call__(self, method, url, headers, body):
        status, resp = super().__call__(method, url, headers, body)
        resp.pop("usage")
        return status, resp


def test_a_vendor_reply_without_usage_still_trips_the_cap():
    t = NoUsageTransport()
    e = VoyageEmbedder("m", "k", t, price_usd_per_mtok=1000.0, cap_usd=0.012)   # each 5-token batch is charged 0.005
    with pytest.raises(SpendCapExceeded):
        for _ in range(100):
            e.embed_documents(["a short text"])
    assert e.usage_missing == 2 and e.spent_usd == pytest.approx(0.01) and len(t.requests) == 2


@pytest.mark.parametrize("url", ["http://example.test/v1", "file:///etc/passwd", "ftp://example.test"])
def test_a_base_url_that_is_not_https_makes_the_plan_not_ok(url):
    cfg = config_from_env(dict(FULL, VOYAGE_BASE_URL=url))
    assert any("https" in m for m in cfg["missing"])
    assert plan_live_run(["d"], ["q"], cfg, 1.0)["ok"] is False


# R2-lanes-a-26: a bad reply shape is an EmbeddingError, a length mismatch is an error, CJK is not under-counted,
# and a URL is printed without its credentials.
@pytest.mark.parametrize("data", [["x"], [{"embedding": "abc"}], [{"embedding": [1, "a"]}], [{"embedding": [float("nan")]}],
                                  "text", [{"embedding": [1.0], "index": "0"}]])
def test_a_malformed_reply_is_an_embedding_error_not_a_traceback(data):
    def bad(method, url, headers, body):
        return 200, {"data": data}

    e, _ = embedder(transport=bad)
    with pytest.raises(EmbeddingError):
        e.embed_documents(["one"])


def test_cosine_refuses_vectors_of_different_length():
    with pytest.raises(ValueError):
        cosine([1.0, 0.0], [1.0])


def test_estimate_tokens_does_not_undercount_cjk_text():
    assert estimate_tokens(["\u4e2d" * 400]) >= 400
    assert estimate_tokens(["a" * 300]) == 101


def test_safe_url_drops_credentials_path_and_query():
    from embed_compare import safe_url
    assert safe_url("https://u:tok@host.example/v1?key=1") == "https://host.example"
    assert safe_url("https://host.example:8443/v1") == "https://host.example:8443"


def test_evaluate_embedder_refuses_empty_items_or_corpus():
    with pytest.raises(ValueError):
        evaluate_embedder(toy_embed, toy_embed, {"a": "text"}, [])
    with pytest.raises(ValueError):
        evaluate_embedder(toy_embed, toy_embed, {}, [{"id": "q", "question": "x", "relevant_doc_ids": ["a"]}])
