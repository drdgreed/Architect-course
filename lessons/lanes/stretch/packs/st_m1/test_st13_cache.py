# ST-1.3 acceptance tests: a semantic cache for PP-1 with a measured latency and cost delta.
# Offline: fake clock, fake assistant, the offline toy embedder. Your module: semantic_cache.py in LAB_DIR.
import time

import pytest
from fakes import FakeAssistant, FakeClock, load_workload
from pp1_text import toy_embed
from semantic_cache import (CachedAssistant, SemanticCache, replay, salient_match, salient_tokens, summarize, sweep)

WORKLOAD = load_workload()


def make_cache(clock, **kw):
    kw.setdefault("threshold", 0.6)
    return SemanticCache(toy_embed, clock=clock.now, **kw)


def rec(group="g", **kw):
    return dict({"answer": "answer for " + group, "group": group, "input_tokens": 3000, "output_tokens": 300}, **kw)


def run(threshold=0.6, guard=salient_match, **replay_kw):
    clock = FakeClock()
    cache = SemanticCache(toy_embed, threshold=threshold, clock=clock.now, guard=guard)
    assistant = FakeAssistant(clock, WORKLOAD)
    rows = replay(WORKLOAD, assistant, clock, cache, **replay_kw)
    return rows, assistant, cache


def baseline():
    clock = FakeClock()
    return replay(WORKLOAD, FakeAssistant(clock, WORKLOAD), clock)


# ---- the cache -------------------------------------------------------------------------------------------------
def test_constructor_validates_its_arguments():
    c = FakeClock()
    with pytest.raises(ValueError):
        SemanticCache(toy_embed, threshold=0.0, clock=c.now)
    with pytest.raises(ValueError):
        SemanticCache(toy_embed, threshold=1.5, clock=c.now)
    with pytest.raises(ValueError):
        SemanticCache(toy_embed, ttl_s=0, clock=c.now)
    with pytest.raises(ValueError):
        SemanticCache(toy_embed)                      # no clock: real time must never be the silent default


def test_exact_repeat_and_paraphrase_hit_and_unrelated_question_misses():
    c = FakeClock()
    cache = make_cache(c)
    r = rec("return-window")
    assert cache.put("How long do I have to return a hub for a full refund?", r) is True
    # get returns a copy (R-LA-29), so compare by value, not identity
    assert cache.get("How long do I have to return a hub for a full refund?") == r
    assert cache.get("What is the return window for a hub refund?") == r
    assert cache.get("How do I reset my password?") is None
    assert cache.counts["hit"] == 2 and cache.counts["miss"] == 1


def test_entries_expire_after_the_ttl_on_the_injected_clock():
    c = FakeClock()
    cache = make_cache(c, ttl_s=60)
    cache.put("How long is the standard warranty on a hub?", rec("w"))
    c.advance(60)
    assert cache.get("How long is the standard warranty on a hub?") is not None     # exactly at the ttl is still fresh
    c.advance(0.5)
    assert cache.get("How long is the standard warranty on a hub?") is None
    assert cache.counts["expired"] == 1 and len(cache) == 0


def test_a_new_corpus_version_drops_old_answers():
    c = FakeClock()
    cache = make_cache(c, corpus_version="2026-12-01")
    cache.put("What restocking fee applies to an opened hub?", rec("fee"))
    cache.set_corpus_version("2026-12-09")
    assert len(cache) == 0
    assert cache.get("What restocking fee applies to an opened hub?") is None
    cache.put("What restocking fee applies to an opened hub?", rec("fee-new"))
    assert cache.get("What restocking fee applies to an opened hub?")["answer"] == "answer for fee-new"


@pytest.mark.parametrize("flag", ["refused", "escalate", "personalized"])
def test_refusals_escalations_and_personalised_answers_are_never_stored(flag):
    cache = make_cache(FakeClock())
    assert cache.put("Where is my order 1234?", rec("x", **{flag: True})) is False
    assert len(cache) == 0 and cache.counts["refused_store"] == 1


def test_the_oldest_entry_is_evicted_first_when_full():
    cache = make_cache(FakeClock(), max_entries=2, guard=None)
    cache.put("alpha shipping Canada", rec("a"))
    cache.put("bravo warranty length", rec("b"))
    cache.put("charlie restocking fee", rec("c"))
    assert len(cache) == 2 and cache.counts["evicted"] == 1
    assert cache.get("alpha shipping Canada") is None
    assert cache.get("bravo warranty length") is not None


# ---- the guard -------------------------------------------------------------------------------------------------
def test_salient_tokens_pick_up_places_numbers_and_qualifiers_in_any_position_and_case_but_not_a_lone_I():
    assert salient_tokens("How much does shipping to Canada cost?") == {"canada"}
    assert salient_tokens("What is the dispute limit for Tier 2 agents?") == {"tier", "2"}
    assert salient_tokens("Is there a restocking fee when I return an opened hub?") == {"opened"}
    # The first version ignored the first word and anything in lowercase, which served the Canada answer for Germany.
    assert salient_tokens("Canada shipping") == {"canada"}
    assert salient_tokens("how much does shipping to canada cost?") == {"canada"}
    assert salient_tokens("I want to return it") == frozenset()
    assert salient_match("How long do I have to return a hub?", "What is the return window for a hub?")


def test_the_guard_blocks_a_near_identical_question_about_a_different_place_and_picks_the_next_best_entry():
    c = FakeClock()
    cache = make_cache(c, threshold=0.6)
    cache.put("How much does shipping to Canada cost?", rec("ship-canada"))
    assert cache.get("How much does shipping to Germany cost?") is None
    assert cache.counts["guarded"] == 1
    cache.put("How much does shipping to Germany cost?", rec("ship-germany"))
    assert cache.get("What does it cost to ship to Germany?")["group"] == "ship-germany"     # skips the closer Canada entry
    loose = make_cache(c, threshold=0.6, guard=None)
    loose.put("How much does shipping to Canada cost?", rec("ship-canada"))
    assert loose.get("How much does shipping to Germany cost?")["group"] == "ship-canada"    # the privacy-style failure


# ---- the replay: measured with an injected clock ----------------------------------------------------------------
def test_baseline_without_a_cache_is_one_model_call_per_request():
    rows = baseline()
    s = summarize(rows)
    assert s["hits"] == 0 and s["hit_rate"] == 0.0
    assert s["mean_latency_s"] == pytest.approx(1.8)
    assert s["total_cost_usd"] == pytest.approx(20 * 0.009)      # 3000 in at $2 and 300 out at $10 per million tokens


def test_reference_setting_saves_most_of_the_cost_and_latency_with_no_wrong_answers():
    rows, assistant, cache = run(0.6)
    s = summarize(rows, baseline())
    assert s["hits"] == 12 and s["false_hits"] == 0
    assert len(assistant.calls) == 8                              # a hit never calls the model
    assert s["mean_latency_s"] == pytest.approx((8 * 1.85 + 12 * 0.05) / 20)
    assert s["latency_saved_pct"] == pytest.approx(57.2, abs=0.1)
    assert s["cost_saved_pct"] == pytest.approx(60.0, abs=0.1)
    assert s["cost_saved_usd"] == pytest.approx(12 * 0.009)


def test_without_the_guard_the_same_threshold_returns_wrong_answers():
    rows, _, _ = run(0.6, guard=None)
    s = summarize(rows)
    assert s["false_hits"] >= 3 and s["false_hit_rate"] > 0.2
    wrong = [r for r in rows if r["source"] == "cache" and r["served_group"] != r["group"]]
    assert {"w05", "w10", "w11"} <= {r["id"] for r in wrong}


def test_a_strict_threshold_alone_avoids_wrong_answers_only_by_giving_up_most_of_the_savings():
    strict = summarize(run(0.8, guard=None)[0])
    guarded = summarize(run(0.6)[0])
    assert strict["false_hits"] == 0
    assert guarded["hit_rate"] > 2 * strict["hit_rate"]


def test_hit_rate_never_rises_as_the_threshold_rises():
    out = sweep(WORKLOAD, lambda c: FakeAssistant(c, WORKLOAD), FakeClock, toy_embed, [0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    rates = [s["hit_rate"] for s in out]
    assert rates == sorted(rates, reverse=True) and rates[0] > rates[-1]
    assert [s["threshold"] for s in out] == [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    assert all(s["false_hits"] == 0 for s in out)                 # with the guard on


def test_a_paid_embedding_lookup_can_cancel_the_saving():
    cheap = summarize(run(0.6, lookup_cost_usd=0.0001)[0], baseline())
    dear = summarize(run(0.6, lookup_cost_usd=0.02)[0], baseline())
    assert 0 < cheap["cost_saved_usd"] < 12 * 0.009
    assert dear["cost_saved_usd"] < 0                              # every request pays the lookup, hits save only 0.009


def test_personalised_requests_bypass_the_cache_and_are_never_stored():
    c = FakeClock()
    cache = make_cache(c)
    assistant = FakeAssistant(c, WORKLOAD)
    wrapper = CachedAssistant(assistant, cache, c.sleep, lookup_s=0.05)
    q = WORKLOAD[0]["question"]
    for _ in range(2):
        _, source, _ = wrapper.ask(q, personalized=True)
        assert source == "bypass"
    assert len(assistant.calls) == 2 and len(cache) == 0 and c.now() == pytest.approx(1000 + 2 * 1.8)   # no lookup time either


def test_nothing_reads_the_real_clock_or_sleeps(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("real time was used")
    monkeypatch.setattr(time, "sleep", boom)
    monkeypatch.setattr(time, "time", boom)
    monkeypatch.setattr(time, "monotonic", boom)
    rows, _, _ = run(0.6)
    assert len(rows) == 20


def test_summarize_edges():
    rows = baseline()
    assert summarize(rows)["false_hit_rate"] == 0.0
    with pytest.raises(ValueError):
        summarize([])


# ---- R-LA-02, R-LA-29: the guard no longer depends on capital letters; copies; late writes; one embed per miss ------
@pytest.mark.parametrize("cached,asked", [
    ("how much does shipping to canada cost?", "how much does shipping to germany cost?"),              # all lowercase
    ("Canada shipping cost?", "Germany shipping cost?"),                                                  # place first
    ("canada shipping cost", "germany shipping cost"),                                                    # no punctuation
    ("How much does shipping to Canada cost???", "How much does shipping to Germany cost!"),             # punctuation
    ("what is the dispute limit for tier 2 agents", "what is the dispute limit for tier 3 agents"),     # lowercase tier
    ("is there a restocking fee for an opened hub", "is there a restocking fee for an unopened hub"),
    ("can i get a refund after thirty days", "can i get a refund after forty-five days"),                # words not digits
    ("is shipping free to canada", "is shipping paid to canada"),
])
def test_the_guard_blocks_confusable_pairs_whatever_the_capitalisation(cached, asked):
    cache = make_cache(FakeClock(), threshold=0.5)
    cache.put(cached, rec("a"))
    assert cache.get(asked) is None


def test_the_guard_still_allows_a_lowercase_paraphrase_of_the_same_question():
    cache = make_cache(FakeClock())
    cache.put("how much does shipping to canada cost?", rec("ship-canada"))
    assert cache.get("what does it cost to ship to canada") is not None


def test_a_caller_who_edits_a_returned_record_does_not_change_the_cache():
    cache = make_cache(FakeClock())
    original = rec("a")
    cache.put("Where is the Tier 2 limit written?", original)
    got = cache.get("Where is the Tier 2 limit written?")
    got["answer"] = "POISONED"
    original["answer"] = "ALSO CHANGED"
    assert cache.get("Where is the Tier 2 limit written?")["answer"] == "answer for a"


def test_an_answer_built_before_a_corpus_change_is_not_stored_under_the_new_version():
    c = FakeClock()
    cache = make_cache(c, corpus_version="v1")

    def ask(q):
        cache.set_corpus_version("v2")        # the corpus changes while the model is answering
        return rec("built-from-v1")

    wrapper = CachedAssistant(ask, cache, c.sleep)
    wrapper.ask("What is the Tier 2 limit for disputes?")
    assert len(cache) == 0 and cache.counts["stale_store"] == 1


def test_a_miss_embeds_the_question_once():
    calls = []

    def counting(texts):
        calls.extend(texts)
        return toy_embed(texts)

    c = FakeClock()
    cache = SemanticCache(counting, clock=c.now)
    wrapper = CachedAssistant(lambda q: rec("a"), cache, c.sleep)
    wrapper.ask("How long is the standard warranty on a hub?")
    assert calls.count("How long is the standard warranty on a hub?") == 1


def test_the_least_recently_used_entry_is_evicted_not_the_one_just_used():
    cache = make_cache(FakeClock(), max_entries=2, guard=None)
    cache.put("alpha shipping Canada", rec("a"))
    cache.put("bravo warranty length", rec("b"))
    assert cache.get("alpha shipping Canada") is not None      # alpha is now the most recently used
    cache.put("charlie restocking fee", rec("c"))
    assert cache.get("bravo warranty length") is None
    assert cache.get("alpha shipping Canada") is not None


def test_non_ascii_words_stay_whole():
    assert salient_tokens("Shipping to Z\u00fcrich") == {"z\u00fcrich"}


def test_build_lexicon_collects_capitalised_names_that_do_not_start_a_sentence():
    from semantic_cache import build_lexicon
    lex = build_lexicon(["Hubs ship to Canada and Germany. Returns go through Tier 2 support."])
    assert {"canada", "germany", "tier"} <= lex and "returns" not in lex


# R2-lanes-a-24: numbers are validated; a zero baseline latency gives no percentage instead of a crash.
@pytest.mark.parametrize("kw", [{"ttl_s": float("nan")}, {"ttl_s": float("inf")}, {"ttl_s": True},
                                {"max_entries": float("nan")}, {"max_entries": True}, {"max_entries": 2.5},
                                {"threshold": True}, {"threshold": float("nan")}])
def test_cache_settings_that_would_silently_disable_a_control_are_refused(kw):
    with pytest.raises(ValueError):
        SemanticCache(toy_embed, clock=FakeClock().now, **kw)


def test_summarize_with_a_zero_latency_baseline_does_not_divide_by_zero():
    row = {"id": "a", "group": "g", "served_group": "g", "source": "model", "latency_s": 0.0, "cost_usd": 1.0}
    assert summarize([row], [row])["latency_saved_pct"] is None
