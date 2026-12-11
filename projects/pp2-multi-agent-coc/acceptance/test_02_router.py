"""R1 (routing pattern): intent classification with a confidence floor."""
import json

import pytest

from fakes import FakeLLM, route

CASES = [
    ("order_status", "order_agent"),
    ("refund_request", "order_agent"),
    ("policy_question", "policy_agent"),
    ("complaint", "policy_agent"),
    ("account_update", "order_agent"),
    ("escalation", "human_queue"),
    ("unknown", "human_queue"),
]


@pytest.mark.parametrize("intent,agent", CASES)
def test_each_intent_goes_to_its_agent(intent, agent):
    from app.router import classify

    r = classify("some message", FakeLLM(route=route(intent, 0.9)))
    assert r.intent.value == intent and r.next_agent == agent and r.confidence == pytest.approx(0.9)


def test_low_confidence_is_forced_to_escalation_even_for_a_clear_intent():
    from app.router import classify

    r = classify("refund me", FakeLLM(route=route("refund_request", 0.59)))
    assert r.intent.value == "escalation" and r.next_agent == "human_queue"


def test_confidence_exactly_at_the_threshold_is_accepted():
    from app.router import classify

    assert classify("x", FakeLLM(route=route("refund_request", 0.6))).intent.value == "refund_request"


@pytest.mark.parametrize("raw", ["not json at all", "[]", '{"intent": "order_status"}', '{"confidence": 0.9}',
                                 json.dumps({"intent": "make_coffee", "confidence": 0.99}),
                                 json.dumps({"intent": "order_status", "confidence": 1.5}),
                                 json.dumps({"intent": "order_status", "confidence": "high"}),
                                 json.dumps({"intent": "order_status", "confidence": True}), ""])
def test_unparseable_or_invalid_output_falls_back_to_unknown_and_a_human(raw):
    from app.router import classify

    r = classify("x", FakeLLM(route=raw))
    assert r.intent.value == "unknown" and r.next_agent == "human_queue" and r.confidence == 0.0


def test_a_code_fenced_json_reply_is_accepted():
    from app.router import classify

    raw = "```json\n" + route("order_status", 0.8) + "\n```"
    assert classify("x", FakeLLM(route=raw)).intent.value == "order_status"


def test_router_uses_the_route_role_and_sends_the_customer_text():
    from app.router import classify

    llm = FakeLLM(route=route("order_status"))
    classify("where is ORD-10001", llm)
    assert llm.roles == ["route"] and "where is ORD-10001" in llm.calls[0]["prompt"]


def test_router_spends_one_turn_and_some_budget_when_given_one():
    from app.budget import Budget
    from app.router import classify

    b = Budget(5, 1.0)
    classify("x", FakeLLM(route=route("order_status")), b)
    assert b.turns == 1 and b.spent_usd > 0


def test_router_stops_at_the_turn_cap():
    from app.budget import Budget, TurnCapExceeded
    from app.router import classify

    b = Budget(1, 1.0)
    b.start_turn()
    with pytest.raises(TurnCapExceeded):
        classify("x", FakeLLM(route=route("order_status")), b)
