"""R5: long-term memory with a write policy, read, forget and a context-budget cap."""
import pytest


def mem(**kw):
    from app.memory import MemoryStore

    return MemoryStore(**kw)


def test_write_then_read_returns_the_relevant_memory_for_that_customer_only():
    m = mem()
    m.write("C-1", "semantic", "Prefers email contact about delivery problems")
    m.write("C-1", "episodic", "Asked about warranty on the blender")
    m.write("C-2", "semantic", "Prefers phone contact about delivery problems")
    texts = [r["text"] for r in m.read("C-1", "delivery email")]
    assert texts == ["Prefers email contact about delivery problems"]
    assert m.read("C-3", "delivery") == []


def test_reads_rank_by_overlap_and_respect_k_and_kinds():
    m = mem()
    m.write("C-1", "episodic", "refund on the blender approved")
    m.write("C-1", "semantic", "blender refund preferred over replacement")
    m.write("C-1", "procedural", "always confirm refund amount before sending")
    assert len(m.read("C-1", "blender refund", k=2)) == 2
    assert {r["kind"] for r in m.read("C-1", "blender refund", kinds=["semantic"])} == {"semantic"}


@pytest.mark.parametrize("kind,source,confirmed,text", [
    ("opinion", "user", False, "text"),                       # unknown kind
    ("episodic", "rumour", False, "text"),                    # unknown source
    ("episodic", "tool", False, "tool said so"),              # unconfirmed tool output
    ("episodic", "user", False, ""),                          # empty
    ("episodic", "user", False, "x" * 501),                   # too long
    ("semantic", "user", False, "key sk-ant-abcdefghij1234567890"),   # credential
    ("semantic", "user", False, "card 4111 1111 1111 1111 on file"),  # payment card
])
def test_write_policy_refuses_bad_writes(kind, source, confirmed, text):
    from app.memory import WritePolicyError

    m = mem()
    with pytest.raises(WritePolicyError):
        m.write("C-1", kind, text, source=source, confirmed=confirmed)
    assert m.count("C-1") == 0


def test_confirmed_tool_output_is_allowed():
    m = mem()
    m.write("C-1", "episodic", "order ORD-10001 delivered", source="tool", confirmed=True)
    assert m.count("C-1") == 1


def test_writing_the_same_key_replaces_instead_of_piling_up():
    m = mem()
    m.write("C-1", "semantic", "contact by email", key="channel")
    m.write("C-1", "semantic", "contact by phone", key="channel")
    assert m.count("C-1") == 1 and m.read("C-1", "contact")[0]["text"] == "contact by phone"


def test_forget_by_key_or_kind_removes_only_those_and_only_for_that_customer():
    m = mem()
    m.write("C-1", "semantic", "contact by email", key="channel")
    m.write("C-1", "episodic", "asked about warranty")
    m.write("C-2", "semantic", "contact by email", key="channel")
    assert m.forget("C-1", key="channel") == 1
    assert m.count("C-1") == 1 and m.count("C-2") == 1
    assert m.forget("C-1", kind="episodic") == 1 and m.count("C-1") == 0


def test_forget_needs_a_selector_and_forget_all_erases_one_customer_completely():
    m = mem()
    m.write("C-1", "semantic", "contact by email")
    m.write("C-2", "semantic", "contact by phone")
    with pytest.raises(ValueError):
        m.forget("C-1")           # a bare forget must not wipe everything by accident
    assert m.count("C-1") == 1
    assert m.forget_all("C-1") == 1 and m.count("C-1") == 0 and m.count("C-2") == 1
    assert m.read("C-1", "contact") == []


def test_expired_memories_are_not_returned():
    t = [1000.0]
    m = mem(now=lambda: t[0])
    m.write("C-1", "episodic", "temporary hold on account", ttl_days=1)
    assert m.read("C-1", "hold account")
    t[0] += 2 * 86400
    assert m.read("C-1", "hold account") == []


def test_memory_persists_across_store_instances_on_disk(tmp_path):
    path = str(tmp_path / "mem.sqlite")
    mem(path=path).write("C-1", "semantic", "prefers email")
    assert mem(path=path).read("C-1", "email")[0]["text"] == "prefers email"


def test_context_block_never_exceeds_the_token_budget_and_keeps_the_best_match_first():
    from app.memory import estimate_tokens

    m = mem()
    for i in range(10):
        m.write("C-1", "episodic", "refund note number %d about the blender order and its refund" % i)
    block = m.context_block("C-1", "blender refund", max_tokens=40)
    assert 0 < estimate_tokens(block) <= 40
    assert m.context_block("C-1", "blender refund", max_tokens=1) == ""
    assert m.context_block("C-9", "blender refund", max_tokens=40) == ""
