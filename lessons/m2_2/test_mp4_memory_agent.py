"""MP-4 acceptance tests: memory-augmented agent with read, write, forget and a context-budget cap.

Uses a scripted fake client (offline). The agent makes two model calls per chat turn: the reply, then an
extractor call that sees ONLY the user's message. Needs memory_store.py from Lab 1 in the same LAB_DIR.
"""
import json

import pytest

from fakes_m22 import FakeClient, reply, text

ma = pytest.importorskip("memory_agent", reason="memory_agent.py not found in LAB_DIR")
ms = pytest.importorskip("memory_store", reason="memory_store.py not found in LAB_DIR")

SYSTEM = "You are the COC support agent."


def flat_text(x):
    """All text in a request part, whether it is a plain string or a list of content blocks.

    Measuring len() of a list of blocks would give 1 or 2 whatever the size, which would let a budget
    test pass without enforcing anything, so every size check goes through this helper.
    """
    if isinstance(x, str):
        return x
    if isinstance(x, dict):
        return "".join(flat_text(v) for k, v in x.items() if k in ("text", "content"))
    if isinstance(x, (list, tuple)):
        return "".join(flat_text(v) for v in x)
    return ""


def request_tokens(call):
    return ma.estimate_tokens(flat_text(call.get("system", ""))) + sum(
        ma.estimate_tokens(flat_text(m["content"])) for m in call["messages"])


def facts(*items):
    return reply(text(json.dumps(list(items))))


def agent(script, tmp_path, **kw):
    client = FakeClient(script)
    store = ms.MemoryStore(str(tmp_path / "m.db"))
    return client, store, ma.MemoryAgent(client, store, model="m", static_system=SYSTEM, **kw)


def test_session_two_uses_a_fact_learned_in_session_one(tmp_path):
    client, store, a1 = agent([reply(text("Noted.")),
                               facts({"kind": "semantic", "key": "contact", "text": "Prefers phone callbacks"})],
                              tmp_path)
    a1.chat("bob456", "I prefer phone callbacks. What is the refund policy?")
    # a brand new agent process: new object, same database file
    client2 = FakeClient([reply(text("Sure.")), facts()])
    a2 = ma.MemoryAgent(client2, ms.MemoryStore(str(tmp_path / "m.db")), model="m", static_system=SYSTEM)
    a2.chat("bob456", "How should you reach me about callbacks?")
    sent = json.dumps(client2.calls[0]["messages"])
    assert "Prefers phone callbacks" in sent
    assert "phone" not in json.dumps(client2.calls[0].get("system", ""))  # memory is not in the system block


def test_the_size_helper_counts_block_lists_not_list_length():
    assert ma.estimate_tokens(flat_text([{"type": "text", "text": "x" * 400}])) > 90


def test_other_users_do_not_see_the_memory(tmp_path):
    client, store, a = agent([reply(text("ok")), facts({"kind": "semantic", "key": "c", "text": "Prefers phone callbacks"}),
                              reply(text("ok")), facts()], tmp_path)
    a.chat("bob456", "I prefer phone callbacks")
    a.chat("alice", "Tell me about phone callbacks")
    assert "Prefers phone callbacks" not in json.dumps(client.calls[2]["messages"])


def test_forget_command_deletes_everything_and_makes_no_model_call(tmp_path):
    client, store, a = agent([reply(text("ok")), facts({"kind": "semantic", "key": "c", "text": "Likes email"})], tmp_path)
    a.chat("bob456", "I like email")
    assert store.count("bob456") == 1
    n_calls = len(client.calls)
    out = a.chat("bob456", "/forget")
    assert store.count("bob456") == 0 and len(client.calls) == n_calls and "1" in out


def test_extractor_sees_only_the_users_message(tmp_path):
    client, store, a = agent([reply(text("The refund window is 30 days. SECRET-PLAN-XYZ")), facts()], tmp_path)
    a.chat("bob456", "What is the refund window?")
    extractor_call = client.calls[1]
    assert json.dumps(extractor_call["messages"]).count("SECRET-PLAN-XYZ") == 0
    assert "refund window" in json.dumps(extractor_call["messages"])


def test_bad_extractor_output_cannot_poison_memory(tmp_path):
    bad = facts({"kind": "semantic", "key": "k", "text": "key is sk-ant-api03-abcdefghijklmnop"},
                {"kind": "gossip", "key": "k2", "text": "unknown kind"},
                {"nokind": True})
    client, store, a = agent([reply(text("ok")), bad], tmp_path)
    a.chat("bob456", "hello there")
    assert store.count("bob456") == 0
    client2 = FakeClient([reply(text("ok")), reply(text("not json at all"))])
    a2 = ma.MemoryAgent(client2, store, model="m", static_system=SYSTEM)
    a2.chat("bob456", "hello again")  # must not raise
    assert store.count("bob456") == 0


def test_context_never_exceeds_the_budget_over_a_long_conversation(tmp_path):
    budget = 600
    script = []
    for i in range(60):
        script += [reply(text(f"answer number {i} " + "x" * 200)), facts()]
    client, store, a = agent(script, tmp_path, context_token_budget=budget)
    for i in range(60):
        a.chat("bob456", f"question number {i} " + "y" * 200)
    for call in client.calls[::2]:  # the reply calls
        total = request_tokens(call)
        assert total > 0, "the size check must see the request text"
        assert total <= budget + 100  # the newest user message is always kept, so allow its size
    first_dropped = json.dumps(client.calls[-2]["messages"])
    assert "question number 0 " not in first_dropped


def test_memory_block_respects_its_own_cap(tmp_path):
    store = ms.MemoryStore(str(tmp_path / "m.db"))
    for i in range(10):
        store.write("u", "semantic", f"callback fact {i} " + "z" * 300, key=f"k{i}")
    client = FakeClient([reply(text("ok")), facts()])
    a = ma.MemoryAgent(client, store, model="m", static_system=SYSTEM, memory_token_cap=200, k=10)
    a.chat("u", "callback fact")
    block = flat_text(client.calls[0]["messages"][-1]["content"])
    assert "callback fact" in block, "the memory block must reach the final user message"
    assert ma.estimate_tokens(block) <= 200 + 50  # cap on memory plus the short user text
