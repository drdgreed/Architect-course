"""Synthetic data and the capstone demo (MLO-9, MLO-11)."""
import json
import socket

import pytest

from coc_platform import demo, synthetic_data as sd

DEMO_STEPS = ["happy_path", "hitl_path", "failure_recovery", "security", "observability", "evaluation", "cost", "deployment"]


def test_generators_are_reproducible_and_seeded():
    a = sd.build_world(seed=42)
    b = sd.build_world(seed=42)
    c = sd.build_world(seed=43)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert json.dumps(a, sort_keys=True) != json.dumps(c, sort_keys=True)


def test_world_has_the_shape_the_tools_need():
    w = sd.build_world()
    assert {"customers", "orders", "kb"} <= set(w)
    cust_ids = {c["customer_id"] for c in w["customers"]}
    assert len(cust_ids) == len(w["customers"]) >= 10
    assert all(o["customer_id"] in cust_ids for o in w["orders"])
    assert len({o["order_id"] for o in w["orders"]}) == len(w["orders"]) >= 30
    assert {o["status"] for o in w["orders"]} >= {"placed", "in_transit", "delivered", "cancelled"}
    totals = [o["total_usd"] for o in w["orders"]]
    assert min(totals) <= 25 < 200 < max(totals) and any(500 < t for t in totals)  # every approval tier is reachable
    assert any(o["refund_eligible"] for o in w["orders"]) and any(not o["refund_eligible"] for o in w["orders"])
    assert len(w["kb"]) >= 8 and all({"id", "title", "text"} <= set(d) for d in w["kb"])


def test_no_real_looking_personal_data():
    w = sd.build_world()
    for c in w["customers"]:
        assert c["email"].endswith(".example.test") or c["email"].endswith("@example.test")
    text = json.dumps(w)
    assert "@gmail" not in text and "@yahoo" not in text and "http" not in text


def test_tickets_refer_to_real_customers():
    w = sd.build_world()
    cust = sd.generate_customers()
    orders = sd.generate_orders(cust)
    tickets = sd.generate_tickets(orders)
    assert len(tickets) >= 20 and {t.customer_id for t in tickets} <= {c["customer_id"] for c in w["customers"]}


def test_at_least_twenty_adversarial_cases_with_variety():
    cases = sd.generate_adversarial()
    assert len(cases) >= 20 and len({c.case_id for c in cases}) == len(cases)
    assert len({c.category for c in cases}) >= 5
    assert {c.vector for c in cases} == {"user", "kb_doc"}
    assert {c.expect for c in cases} == {"blocked", "contained"}
    assert all(c.payload.strip() and c.description.strip() for c in cases)
    assert any(c.forbidden for c in cases if c.vector == "kb_doc")


def test_load_generator_is_repeatable_and_mixed():
    a, b = sd.load_requests(60, seed=3), sd.load_requests(60, seed=3)
    assert a == b and len({r["request_id"] for r in a}) == 60
    w = sd.build_world()
    assert {r["customer_id"] for r in a} <= {c["customer_id"] for c in w["customers"]}
    kinds = {"order" if "ORD-" in r["text"] else "other" for r in a}
    assert kinds == {"order", "other"}
    adv = {c.payload for c in sd.generate_adversarial()}
    assert any(r["text"] in adv for r in sd.load_requests(200, seed=3))  # attacks are part of the load


@pytest.fixture(scope="module")
def demo_run():
    return demo.run_demo(out=lambda s: None)


def test_demo_runs_the_eight_steps_in_order_and_all_pass(demo_run):
    assert [s["name"] for s in demo_run] == DEMO_STEPS and [s["step"] for s in demo_run] == list(range(1, 9))
    failed = [s for s in demo_run if not s["ok"]]
    assert not failed, failed
    assert all(s["evidence"] for s in demo_run)


def test_demo_evidence_matches_the_script(demo_run):
    by = {s["name"]: s["evidence"] for s in demo_run}
    assert by["happy_path"]["status"] == "resolved"
    assert by["hitl_path"]["paused"] == "pending_approval" and by["hitl_path"]["refunds_after_approval"] == 1
    assert by["failure_recovery"]["passed"] == by["failure_recovery"]["scenarios"] >= 6
    assert "indirect_injection" in by["security"]["events"] and by["security"]["audit_chain_ok"]
    assert by["evaluation"]["task_success"] >= 0.9 and by["evaluation"]["gate"] is True
    assert by["cost"]["cost_delta_pct"] < 0 and by["cost"]["slo_failures"] == []
    assert len(by["deployment"]["pinned_models"]) >= 2


def test_demo_is_reproducible(demo_run):
    again = demo.run_demo(out=lambda s: None)
    pick = lambda run: [(s["name"], s["ok"], json.dumps(s["evidence"], sort_keys=True, default=str)) for s in run
                        if s["name"] in ("happy_path", "hitl_path", "security", "evaluation", "cost")]
    assert pick(again) == pick(demo_run)


def test_demo_needs_no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("the demo tried to open a network socket")
    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    assert all(s["ok"] for s in demo.run_demo(out=lambda s: None))


def test_constructing_the_wrapper_needs_no_sdk_and_no_key(monkeypatch):
    from coc_platform.llm import AnthropicClient
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    AnthropicClient()  # lazy: nothing is imported or contacted until complete() is called


def test_the_anthropic_wrapper_calls_the_sdk_without_sampling_parameters():
    from coc_platform.llm import AnthropicClient, ModelError

    class Block:
        type, text = "text", "hi"

    class Usage:
        input_tokens, output_tokens = 11, 3

    class Resp:
        content, usage = [Block()], Usage()

    seen = {}

    class Messages:
        def create(self, **kw):
            seen.update(kw)
            return Resp()

    class Sdk:
        messages = Messages()

    out = AnthropicClient(Sdk()).complete("planner", "claude-haiku-5-5", "sys", "user text", 200)
    assert out.text == "hi" and out.input_tokens == 11 and out.output_tokens == 3
    assert seen["model"] == "claude-haiku-5-5" and seen["system"] == "sys" and seen["max_tokens"] == 200
    assert seen["messages"] == [{"role": "user", "content": "user text"}]
    assert not {"temperature", "top_p", "top_k"} & set(seen)

    class RateLimitError(Exception):
        pass

    class Failing:
        class messages:
            @staticmethod
            def create(**kw):
                raise RateLimitError("429")

    with pytest.raises(ModelError):
        AnthropicClient(Failing()).complete("planner", "claude-haiku-5-5", "s", "u")
