"""Round 2 regression tests for M2.2 (R2-lessons-m2-m3a-18)."""
import json
import os

import pytest

from fakes_m22 import FakeClient, reply, text

mh = pytest.importorskip("memory_handler", reason="memory_handler.py not found in LAB_DIR")
ma = pytest.importorskip("memory_agent", reason="memory_agent.py not found in LAB_DIR")
ms = pytest.importorskip("memory_store", reason="memory_store.py not found in LAB_DIR")


def test_one_user_cannot_write_more_rows_than_the_cap(tmp_path):
    s = ms.MemoryStore(str(tmp_path / "m.db"))
    for i in range(ms.MAX_ROWS_PER_USER):
        s.write("u1", "semantic", "fact %d" % i)
    with pytest.raises(ms.WritePolicyError):
        s.write("u1", "semantic", "one too many")
    assert s.count("u1") == ms.MAX_ROWS_PER_USER
    s.write("u2", "semantic", "another user is not affected")


def test_a_keyed_write_replaces_in_place_even_at_the_cap(tmp_path):
    s = ms.MemoryStore(str(tmp_path / "m.db"))
    s.write("u1", "semantic", "pinned", key="k")
    for i in range(ms.MAX_ROWS_PER_USER - 1):
        s.write("u1", "semantic", "fact %d" % i)
    s.write("u1", "semantic", "pinned again", key="k")  # replaces the keyed row, so the count does not grow
    assert s.count("u1") == ms.MAX_ROWS_PER_USER


def test_expired_rows_do_not_count_against_the_cap(tmp_path):
    clock = [1000.0]
    s = ms.MemoryStore(str(tmp_path / "m.db"), now=lambda: clock[0])
    for i in range(ms.MAX_ROWS_PER_USER):
        s.write("u1", "semantic", "short lived %d" % i, ttl_days=1)
    clock[0] += 3 * 86400
    s.write("u1", "semantic", "fresh")
    assert s.count("u1") == 1


def test_the_extractor_cannot_add_more_than_a_few_facts_per_turn(tmp_path):
    many = [{"kind": "semantic", "key": "k%d" % i, "text": "fact %d" % i} for i in range(50)]
    client = FakeClient([reply(text("ok")), reply(text(json.dumps(many)))])
    store = ms.MemoryStore(str(tmp_path / "m.db"))
    ma.MemoryAgent(client, store, model="m", static_system="s").chat("u1", "hello there")
    assert store.count("u1") == ma.MAX_FACTS_PER_TURN


def test_an_extractor_failure_is_logged_not_swallowed_silently(tmp_path, caplog):
    class Boom(FakeClient):
        def create(self, **kw):
            if len(self.calls) >= 1:
                raise RuntimeError("extractor down")
            return super().create(**kw)
    client = Boom([reply(text("ok"))])
    store = ms.MemoryStore(str(tmp_path / "m.db"))
    with caplog.at_level("WARNING"):
        assert ma.MemoryAgent(client, store, model="m", static_system="s").chat("u1", "hello there") == "ok"
    assert "memory extraction failed" in caplog.text


def test_view_does_not_list_through_a_symlinked_folder(tmp_path):
    h = mh.MemoryToolHandler(str(tmp_path / "store"))
    h.handle({"command": "create", "path": "/memories/a.md", "file_text": "x"})
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private-name.txt").write_text("secret")
    try:
        os.symlink(str(outside), str(tmp_path / "store" / "link"))
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not available")
    out = h.handle({"command": "view", "path": "/memories"})
    assert "private-name.txt" not in out["content"]
