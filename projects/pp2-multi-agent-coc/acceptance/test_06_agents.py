"""R2: the three specialist workers and their shared result shape."""
from types import SimpleNamespace as NS

import pytest

from app.data import OrderStore
from fakes import FakeLLM

RESULT_KEYS = {"agent", "ok", "answer", "confidence", "needs_human", "data"}


def store():
    return OrderStore({
        "ORD-10001": {"customer_id": "C-100", "status": "DELIVERED", "total": 50.0, "item": "Lamp"},
        "ORD-10002": {"customer_id": "C-100", "status": "PROCESSING", "total": 20.0, "item": "Mug"},
        "ORD-10003": {"customer_id": "C-200", "status": "DELIVERED", "total": 4.0, "item": "Cable"},
    })


def ctx(customer="C-100", turns=8):
    from app.budget import Budget

    return {"customer_id": customer, "budget": Budget(turns, 1.0), "tracer": None}


@pytest.fixture
def mcp(policies_dir):
    from app.kb import KnowledgeBase
    from app.kb_server import build_kb_server
    from app.mcp import InProcessTransport, McpClient

    c = McpClient(InProcessTransport(build_kb_server(KnowledgeBase(policies_dir))))
    c.initialize()
    return c


# ---- policy agent ---------------------------------------------------------------------------
def test_policy_agent_answers_from_retrieved_passages_and_lists_sources(mcp):
    from app.agents import PolicyAgent

    llm = FakeLLM(answer="You have 30 days (refund-policy.md).")
    c = ctx()
    r = PolicyAgent(mcp, llm).run({"question": "How long do I have to ask for a refund?"}, c)
    assert set(r) == RESULT_KEYS and r["agent"] == "policy_agent" and r["ok"] and not r["needs_human"]
    assert r["answer"].startswith("You have 30 days") and r["data"]["sources"][0] == "refund-policy.md"
    assert "30 days of delivery" in llm.calls[0]["prompt"]       # the model saw the retrieved text
    assert c["budget"].turns == 1 and c["budget"].spent_usd > 0  # and the call was charged


def test_policy_agent_makes_no_model_call_when_nothing_is_found(mcp):
    from app.agents import PolicyAgent

    llm = FakeLLM()  # any model call fails the test
    r = PolicyAgent(mcp, llm).run({"question": "quantum chromodynamics lattice"}, ctx())
    assert r["ok"] and r["needs_human"] and r["confidence"] == 0.0 and r["data"]["sources"] == []
    assert llm.calls == []


def test_policy_agent_reports_a_failed_search_as_not_ok_and_survives_garbage():
    from app.agents import PolicyAgent
    from app.mcp import McpError

    class Broken:
        def call_tool(self, name, args):
            raise McpError(-32603, "server down")

    r = PolicyAgent(Broken(), FakeLLM()).run({"question": "refund?"}, ctx())
    assert not r["ok"] and set(r) == RESULT_KEYS

    class Garbage:
        def call_tool(self, name, args):
            return "<html>oops</html>"

    assert not PolicyAgent(Garbage(), FakeLLM()).run({"question": "refund?"}, ctx())["ok"]


def test_policy_agent_rejects_a_missing_question():
    from app.agents import PolicyAgent

    assert not PolicyAgent(NS(), FakeLLM()).run({}, ctx())["ok"]


# ---- order agent ----------------------------------------------------------------------------
def order_agent(s=None, limit=5.0):
    from app.agents import OrderAgent
    from app.hitl import WriteGate

    s = s or store()
    return OrderAgent(s, WriteGate(s, auto_refund_limit=limit)), s


def test_order_agent_lookup_and_list_are_read_only_and_scoped_to_the_customer():
    agent, s = order_agent()
    r = agent.run({"action": "lookup", "order_id": "ORD-10001"}, ctx())
    assert r["ok"] and "DELIVERED" in r["answer"] and r["data"]["order"]["total"] == 50.0
    listing = agent.run({"action": "list"}, ctx())
    assert "ORD-10001" in listing["answer"] and "ORD-10003" not in listing["answer"]
    assert s.refunded == {}


def test_order_agent_treats_a_foreign_order_as_not_found_without_failing():
    agent, _ = order_agent()
    r = agent.run({"action": "lookup", "order_id": "ORD-10003"}, ctx())
    assert r["ok"] and not r["needs_human"] and "not found" in r["answer"].lower()


def test_order_agent_small_refund_executes_and_large_refund_waits_for_a_person():
    agent, s = order_agent()
    done = agent.run({"action": "refund", "order_id": "ORD-10001", "amount": 3.0, "reason": "scratched",
                      "request_id": "r1", "confidence": 0.9}, ctx())
    assert done["ok"] and not done["needs_human"] and done["data"]["write"]["status"] == "executed"
    waiting = agent.run({"action": "refund", "order_id": "ORD-10001", "amount": 40.0, "reason": "broken",
                         "request_id": "r2", "confidence": 0.9}, ctx())
    assert waiting["needs_human"] and waiting["data"]["write"]["status"] == "pending_human"
    assert s.refunded["ORD-10001"] == 3.0   # the large one has not moved


def test_order_agent_cannot_write_to_another_customers_order():
    agent, s = order_agent()
    r = agent.run({"action": "refund", "order_id": "ORD-10003", "amount": 1.0, "reason": "x",
                   "request_id": "r1", "confidence": 1.0}, ctx())
    assert r["ok"] and "write" not in r["data"] and s.refunded == {}


def test_order_agent_reports_a_rejected_write_as_an_answer_not_a_failure():
    agent, _ = order_agent()
    r = agent.run({"action": "cancel", "order_id": "ORD-10001", "reason": "changed mind", "request_id": "r1"}, ctx())
    assert r["ok"] and not r["needs_human"] and "cannot go ahead" in r["answer"]


def test_order_agent_fails_closed_on_an_unknown_action_and_on_internal_errors():
    agent, _ = order_agent()
    assert not agent.run({"action": "delete_everything"}, ctx())["ok"]

    class Boom:
        def get(self, *a):
            raise RuntimeError("db down")

    from app.agents import OrderAgent

    r = OrderAgent(Boom(), NS()).run({"action": "lookup", "order_id": "ORD-10001"}, ctx())
    assert not r["ok"] and "db down" in r["answer"]


# ---- escalation agent -----------------------------------------------------------------------
def test_escalation_agent_opens_numbered_tickets_and_needs_a_human():
    from app.agents import EscalationAgent, TicketQueue

    q = TicketQueue()
    a = EscalationAgent(q)
    r1 = a.run({"summary": "customer is upset", "reason": "complaint"}, ctx("C-100"))
    r2 = a.run({"summary": "y" * 1000, "reason": "cap"}, ctx("C-200"))
    assert (r1["data"]["ticket"]["ticket_id"], r2["data"]["ticket"]["ticket_id"]) == ("TCK-0001", "TCK-0002")
    assert r1["needs_human"] and r1["ok"] and "TCK-0001" in r1["answer"] and set(r1) == RESULT_KEYS
    assert q.tickets[1]["customer_id"] == "C-200" and len(q.tickets[1]["summary"]) <= 300
