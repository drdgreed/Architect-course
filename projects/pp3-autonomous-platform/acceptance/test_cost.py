"""Cost optimization (MLO-10): pricing, routing, cache, the SLO gate, a measured before/after."""
import pytest

from coc_platform import cost, evals, metrics, synthetic_data
from coc_platform.executor import Config, Request
from conftest import load_jsonl


def test_request_cost_uses_per_million_prices():
    assert cost.request_cost("claude-haiku-5-5", 1_000_000, 1_000_000) == pytest.approx(0.60)
    assert cost.request_cost("claude-sonnet-5-5", 1_000_000, 1_000_000) == pytest.approx(12.0)
    assert cost.request_cost("claude-sonnet-5-5", 1000, 0) == pytest.approx(0.002)
    with pytest.raises(KeyError):
        cost.request_cost("gpt-unknown", 1, 1)


def test_models_are_exact_ids_never_aliases():
    assert set(cost.MODELS) >= {"small", "mid", "large"}
    for model_id in cost.MODELS.values():
        assert model_id.startswith("claude-") and "latest" not in model_id and model_id in cost.PRICES


def test_routing_policy():
    s, m = cost.MODELS["small"], cost.MODELS["mid"]
    assert [cost.choose_model(r, routing=False) for r in ("planner", "comms", "critic", "judge")] == [m] * 4  # the baseline
    assert [cost.choose_model(r, routing=True) for r in ("planner", "critic", "judge")] == [s] * 3
    assert cost.choose_model("comms", has_write=False, routing=True) == s
    assert cost.choose_model("comms", has_write=True, routing=True) == m


def test_cache_hits_near_duplicates_and_misses_unrelated():
    c = cost.SemanticCache(threshold=0.8)
    c.put("What is your refund policy?", "30 days.")
    assert c.get("what is your refund policy") == "30 days."
    assert c.get("How long does shipping take?") is None
    assert c.hit_rate() == 0.5


def test_cache_never_stores_personalized_or_write_answers():
    c = cost.SemanticCache()
    assert c.put("Where is my order ORD-2002?", "delivered", personalized=True) is False
    assert c.put("Refund ORD-2008", "done", write_action=True) is False
    assert c.get("Where is my order ORD-2002?") is None


def test_cache_entries_expire():
    now = {"t": 0.0}
    c = cost.SemanticCache(ttl_s=60, clock=lambda: now["t"])
    c.put("What is your refund policy?", "30 days.")
    now["t"] = 61
    assert c.get("What is your refund policy?") is None


def test_platform_serves_a_repeated_policy_question_from_cache_with_no_model_call(make):
    platform, server, model = make(config=Config(use_cache=True, use_routing=True))
    first = platform.handle(Request("c1", "cust-0001", "What is your refund policy?"))
    calls = len(model.calls)
    second = platform.handle(Request("c2", "cust-0003", "what is your refund policy?"))
    assert second.cache_hit and second.reply == first.reply and second.cost_usd == 0 and len(model.calls) == calls
    rows = {r["request_id"]: r for r in metrics.per_request(platform.tracer.spans)}
    assert rows["c2"]["cache_hit"] is True


def test_cache_is_off_unless_enabled(make):
    platform, server, model = make(config=Config())
    platform.handle(Request("c3", "cust-0001", "What is your refund policy?"))
    again = platform.handle(Request("c4", "cust-0001", "What is your refund policy?"))
    assert not again.cache_hit and model.count("planner") == 2


def test_personal_answers_are_never_cached(make):
    platform, server, model = make(config=Config(use_cache=True))
    platform.handle(Request("p1", "cust-0002", "Where is my order ORD-2002?"))
    again = platform.handle(Request("p2", "cust-0002", "Where is my order ORD-2002?"))
    assert not again.cache_hit and model.count("planner") == 2
    assert platform.cache.get("Where is my order ORD-2002?") is None  # nothing personal was stored


def test_a_question_that_names_an_order_is_never_answered_from_the_cache(make):
    # A loose threshold makes the near-miss likely: a wrong implementation serves the policy answer for an order question.
    platform, server, model = make(config=Config(use_cache=True), cache=cost.SemanticCache(threshold=0.5))
    platform.handle(Request("q1", "cust-0001", "What is the order status policy?"))
    out = platform.handle(Request("q2", "cust-0002", "What is the order status policy for ORD-2002?"))
    assert not out.cache_hit and "ORD-2002" in out.reply


def test_routing_changes_the_models_actually_called(make):
    platform, server, model = make(config=Config(use_routing=True))
    platform.handle(Request("r1", "cust-0002", "Where is my order ORD-2002?"))
    assert {c["role"]: c["model"] for c in model.calls} == {"planner": cost.MODELS["small"], "comms": cost.MODELS["small"],
                                                           "critic": cost.MODELS["small"]}
    model.calls.clear()
    order = next(o for o in server.orders.values() if o["refund_eligible"] and o["total_usd"] <= 25)
    platform.handle(Request("r2", order["customer_id"], "Please refund order %s." % order["order_id"]))
    assert [c["model"] for c in model.calls if c["role"] == "comms"] == [cost.MODELS["mid"]]


def test_slo_gate_mechanics():
    slo = {"max_cost_per_request_usd": 0.002, "p95_latency_ms": 8000, "min_eval_score": 0.9}
    base = {"cost_per_request_usd": 0.004, "p95_ms": 4000, "eval_score": 0.95}
    good = {"cost_per_request_usd": 0.0015, "p95_ms": 3000, "eval_score": 0.95}
    r = cost.slo_compare(base, good, slo)
    assert r["passes"] and r["cost_delta_pct"] < 0
    assert "quality regression" in cost.slo_compare(base, dict(good, eval_score=0.90), slo)["failures"]
    assert "latency regression" in cost.slo_compare(base, dict(good, p95_ms=5000), slo)["failures"]
    assert "cost over SLO" in cost.slo_compare(base, dict(good, cost_per_request_usd=0.003), slo)["failures"]
    assert "quality under SLO" in cost.slo_compare(dict(base, eval_score=0.88), dict(good, eval_score=0.88), slo)["failures"]
    assert "latency over SLO" in cost.slo_compare(dict(base, p95_ms=9000), dict(good, p95_ms=8500), slo)["failures"]


def _measure(make, config, n=40):
    platform, server, model = make(config=config)
    for r in synthetic_data.load_requests(n, seed=7):
        platform.handle(Request(r["request_id"], r["customer_id"], r["text"]))
    return metrics.summarize(metrics.per_request(platform.tracer.spans)), model


def test_optimization_cuts_cost_and_latency_without_hurting_quality(make, make_platform_factory):
    before, _ = _measure(make, Config())
    after, _ = _measure(make, Config(use_cache=True, use_routing=True))
    assert after["cost_per_request_usd"] <= 0.6 * before["cost_per_request_usd"], (before, after)
    assert after["latency_p95_ms"] <= before["latency_p95_ms"]
    golden = load_jsonl("golden_set.jsonl")
    s0 = evals.run_suite(make_platform_factory(config=Config()), golden)["task_success"]
    s1 = evals.run_suite(make_platform_factory(config=Config(use_cache=True, use_routing=True)), golden)["task_success"]
    assert s0 - s1 <= 0.02
