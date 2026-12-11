"""Acceptance tests, M3.7 Lab 3. Offline; the model is a fake."""
import router as r


def test_routing_by_intent_and_steps():
    assert r.route("faq") == "small"
    assert r.route("order_status") == "mid"
    assert r.route("faq", steps_needed=4) == "large"


def test_cascade_stops_at_first_confident_answer():
    seen = []
    def call(model, q):
        seen.append(model)
        return "ok", 0.9
    ans, tier, n = r.cascade("q", call)
    assert (tier, n, seen) == ("small", 1, [r.TIERS["small"]])


def test_cascade_escalates_on_low_confidence_and_stops_at_large():
    def call(model, q):
        return "a", 0.2
    ans, tier, n = r.cascade("q", call)
    assert tier == "large" and n == 3


def test_cascade_escalates_one_step_when_needed():
    def call(model, q):
        return "a", 0.9 if model == r.TIERS["mid"] else 0.3
    assert r.cascade("q", call)[1:] == ("mid", 2)


def test_paraphrase_hits_the_cache():
    c = r.SemanticCache(threshold=0.7)
    c.put("What is your return policy for items", "30 days")
    assert c.get("what is the return policy for my items") == "30 days"


def test_unrelated_query_misses():
    c = r.SemanticCache()
    c.put("What is your return policy", "30 days")
    assert c.get("where is my parcel number 4455") is None


def test_personalized_and_write_answers_are_never_cached():
    c = r.SemanticCache()
    assert c.put("status of order 123", "shipped", personalized=True) is False
    assert c.put("cancel order 123", "done", write_action=True) is False
    assert c.get("status of order 123") is None


def test_ttl_expires_entries():
    t = [0.0]
    c = r.SemanticCache(ttl_s=60, clock=lambda: t[0])
    c.put("return policy details", "30 days")
    assert c.get("return policy details") == "30 days"
    t[0] = 61
    assert c.get("return policy details") is None


def test_hit_rate_is_tracked():
    c = r.SemanticCache()
    c.put("return policy details", "30 days")
    c.get("return policy details")
    c.get("something else entirely different")
    assert c.hit_rate() == 0.5


# ---- review fix R-m3b-06: records and size
def test_queries_that_differ_only_in_an_order_id_never_hit():
    c = r.SemanticCache(threshold=0.7)
    long_q = "What is the status of order %s shipped to Marisol Aldous please"
    c.put(long_q % "ORD-3001", "Delivered")
    assert c.get(long_q % "ORD-3002") is None
    assert c.get(long_q % "ORD-3001") is None      # an id-bearing query is never served from the cache


def test_the_cache_stays_bounded_and_prunes_expired_entries():
    t = [0.0]
    c = r.SemanticCache(ttl_s=1, clock=lambda: t[0])
    for i in range(10000):
        t[0] += 2                                    # every earlier entry has expired by the next put
        c.put("question number word%d about policy" % i, "a")
    assert len(c._items) <= 1
    big = r.SemanticCache(max_items=50, ttl_s=10 ** 9)
    for i in range(500):
        big.put("distinct topic w%d x%d y%d" % (i, i * 7, i * 13), "a")
    assert len(big._items) <= 50


# R2-m3b-06
def test_cache_does_not_serve_a_different_number_or_a_negated_question():
    c = r.SemanticCache()
    assert c.put("Can I return it within 30 days of purchase?", "A")
    assert c.get("Can I return it within 60 days of purchase?") is None
    assert c.get("Can I return it within 30 days of purchase?") == "A"          # control: same question hits
    c2 = r.SemanticCache()
    c2.put("can I return the item", "A")
    assert c2.get("can I not return the item") is None
    assert c2.get("can I return the item") == "A"
