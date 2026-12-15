"""Regression tests for the code-review findings on M2.2 (R-M2M3A-03 to 09).

Each test fails on the pre-fix reference and passes on the fixed one.
"""

import pytest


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
















