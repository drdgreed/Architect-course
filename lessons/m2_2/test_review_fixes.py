"""Regression tests for the code-review findings on M2.2 (R-M2M3A-03 to 09).

Each test fails on the pre-fix reference and passes on the fixed one.
"""
import json
import threading

import pytest

from fakes_m22 import FakeClient, reply, text

mh = pytest.importorskip("memory_handler", reason="memory_handler.py not found in LAB_DIR")
ma = pytest.importorskip("memory_agent", reason="memory_agent.py not found in LAB_DIR")
ms = pytest.importorskip("memory_store", reason="memory_store.py not found in LAB_DIR")
pb = pytest.importorskip("prompt_builder", reason="prompt_builder.py not found in LAB_DIR")


@pytest.fixture
def h(tmp_path):
    return mh.MemoryToolHandler(str(tmp_path / "store"))


MALFORMED = [
    {"command": "view"},
    {"command": "create", "path": "/memories/a.md"},
    {"command": "str_replace", "path": "/memories/a.md"},
    {"command": "insert", "path": "/memories/a.md", "insert_line": "1", "insert_text": "x"},
    {"command": "insert", "path": "/memories/a.md", "insert_line": 0, "insert_text": 5},
    {"command": "view", "path": "/memories/a.md", "view_range": ["a", 2]},
    {"command": "create", "path": "/memories/a.md/b", "file_text": "x"},  # parent is a file
    {"command": "rename", "old_path": "/memories/d", "new_path": "/memories/d/inner"},
]


@pytest.mark.parametrize("cmd", MALFORMED, ids=range(len(MALFORMED)))
def test_malformed_tool_input_returns_is_error_and_never_raises(h, cmd):
    h.handle({"command": "create", "path": "/memories/a.md", "file_text": "l1\nl2\nl3"})
    h.handle({"command": "create", "path": "/memories/d/x.md", "file_text": "x"})
    out = h.handle(cmd)
    assert out["is_error"] is True
    assert "/tmp" not in out["content"] and "/var" not in out["content"]  # no absolute paths echoed


@pytest.mark.parametrize("rng", [[0, 2], [-1, 2], [3, 1], [5, 6]])
def test_view_range_outside_the_file_is_an_error(h, rng):
    h.handle({"command": "create", "path": "/memories/a.md", "file_text": "l1\nl2\nl3"})
    assert h.handle({"command": "view", "path": "/memories/a.md", "view_range": rng})["is_error"]


def test_valid_view_range_still_works(h):
    h.handle({"command": "create", "path": "/memories/a.md", "file_text": "l1\nl2\nl3"})
    out = h.handle({"command": "view", "path": "/memories/a.md", "view_range": [2, -1]})
    assert not out["is_error"] and "l2" in out["content"] and "l1" not in out["content"]


def test_insert_cannot_push_a_file_over_the_size_cap(h):
    h.handle({"command": "create", "path": "/memories/a.md", "file_text": "x"})
    out = h.handle({"command": "insert", "path": "/memories/a.md", "insert_line": 0, "insert_text": "Z" * 30000})
    assert out["is_error"]


def test_file_count_and_total_size_are_bounded(h):
    h1 = mh.MemoryToolHandler(h.base + "-a", max_files=3)
    for i in range(3):
        assert not h1.handle({"command": "create", "path": "/memories/f%d.md" % i, "file_text": "x"})["is_error"]
    assert h1.handle({"command": "create", "path": "/memories/f3.md", "file_text": "x"})["is_error"]
    h2 = mh.MemoryToolHandler(h.base + "-b", max_file_chars=100, max_files=50, max_total_chars=150)
    assert not h2.handle({"command": "create", "path": "/memories/a", "file_text": "y" * 100})["is_error"]
    assert h2.handle({"command": "create", "path": "/memories/b", "file_text": "y" * 100})["is_error"]


def test_writes_leave_no_temp_files(h, tmp_path):
    h.handle({"command": "create", "path": "/memories/a.md", "file_text": "x"})
    h.handle({"command": "str_replace", "path": "/memories/a.md", "old_str": "x", "new_str": "y"})
    import os
    assert os.listdir(h.base) == ["a.md"]


def test_oversized_user_message_is_cut_to_fit_the_context_budget(tmp_path):
    client = FakeClient([reply(text("ok")), reply(text("[]"))])
    a = ma.MemoryAgent(client, ms.MemoryStore(), model="m", static_system="sys", context_token_budget=100)
    a.chat("u", "word " * 5000)
    sent = client.calls[0]["messages"][-1]["content"]
    assert ma.estimate_tokens("sys") + ma.estimate_tokens(sent) <= 100


@pytest.mark.parametrize("payload", [[{"kind": "semantic", "text": 5}],
                                     [{"kind": "semantic", "text": "a", "key": ["x"]}],
                                     [{"kind": "semantic", "text": None}], ["not a dict"]])
def test_malformed_extractor_reply_never_costs_the_answer(payload):
    client = FakeClient([reply(text("the answer")), reply(text(json.dumps(payload)))])
    a = ma.MemoryAgent(client, ms.MemoryStore(), model="m", static_system="sys")
    assert a.chat("u", "hello") == "the answer"


def test_store_rejects_non_string_text_and_key():
    s = ms.MemoryStore()
    with pytest.raises(ms.WritePolicyError):
        s.write("u", "semantic", 5)
    with pytest.raises(ms.WritePolicyError):
        s.write("u", "semantic", "ok", key=["x"])


def test_expired_rows_are_not_counted_and_ttl_zero_is_rejected():
    t = [1000.0]
    s = ms.MemoryStore(now=lambda: t[0])
    s.write("u", "semantic", "likes tea", ttl_days=1)
    s.write("u", "semantic", "likes cake", key="k")
    assert s.count("u") == 2
    t[0] += 2 * 86400
    assert s.count("u") == 1
    for bad in (0, -1, float("nan"), True):
        with pytest.raises(ms.WritePolicyError):
            s.write("u", "semantic", "x", ttl_days=bad)


def test_store_survives_use_from_several_threads(tmp_path):
    s = ms.MemoryStore(str(tmp_path / "m.db"))
    errors = []

    def work(n):
        try:
            for i in range(20):
                s.write("u%d" % n, "semantic", "fact number %d" % i)
        except Exception as exc:  # pragma: no cover
            errors.append(exc)
    ts = [threading.Thread(target=work, args=(n,)) for n in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errors and s.count("u0") == 20


def test_cache_history_tolerates_empty_content_and_uncacheable_blocks():
    kw = dict(model="m", static_system="s", tools=[], dynamic_context="", user_text="q", cache_history=True)
    pb.build_request(history=[{"role": "assistant", "content": []}], **kw)  # no IndexError
    req = pb.build_request(history=[{"role": "assistant", "content": [{"type": "thinking", "thinking": "x"}]}], **kw)
    assert "cache_control" not in req["messages"][0]["content"][-1]
