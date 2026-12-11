"""Lab 2 acceptance tests: client-side memory tool handler. Offline; uses a temp directory.

handle(command_dict) -> {"content": str, "is_error": bool}. Return strings follow the Anthropic
memory tool page, but the tests only pin the parts that matter to behaviour and safety.
"""
import os

import pytest

mh = pytest.importorskip("memory_handler", reason="memory_handler.py not found in LAB_DIR")


@pytest.fixture
def h(tmp_path):
    return mh.MemoryToolHandler(str(tmp_path / "store"))


def run(h, **cmd):
    return h.handle(cmd)


def test_create_view_round_trip_with_line_numbers(h):
    assert not run(h, command="create", path="/memories/notes.txt", file_text="alpha\nbeta\n")["is_error"]
    out = run(h, command="view", path="/memories/notes.txt")
    assert not out["is_error"]
    assert "     1\talpha" in out["content"] and "     2\tbeta" in out["content"]


def test_view_range(h):
    run(h, command="create", path="/memories/n.txt", file_text="1\n2\n3\n4")
    out = run(h, command="view", path="/memories/n.txt", view_range=[2, 3])["content"]
    assert "     2\t2" in out and "     3\t3" in out and "\t1" not in out.split("\n", 1)[1] and "     4\t4" not in out
    tail = run(h, command="view", path="/memories/n.txt", view_range=[3, -1])["content"]
    assert "     4\t4" in tail


def test_view_directory_lists_files_and_first_view_of_empty_root_is_not_an_error(h):
    empty = run(h, command="view", path="/memories")
    assert not empty["is_error"] and "/memories" in empty["content"]
    run(h, command="create", path="/memories/a.txt", file_text="x")
    listing = run(h, command="view", path="/memories")["content"]
    assert "/memories/a.txt" in listing and "\t" in listing


def test_view_missing_path_is_an_error_result(h):
    out = run(h, command="view", path="/memories/nope.txt")
    assert out["is_error"] and "does not exist" in out["content"]


def test_create_existing_file_is_an_error(h):
    run(h, command="create", path="/memories/a.txt", file_text="x")
    assert run(h, command="create", path="/memories/a.txt", file_text="y")["is_error"]


def test_str_replace_unique_missing_and_duplicate(h):
    run(h, command="create", path="/memories/p.txt", file_text="color: blue\nsize: big\nsize: big")
    assert not run(h, command="str_replace", path="/memories/p.txt", old_str="color: blue", new_str="color: green")["is_error"]
    assert "color: green" in run(h, command="view", path="/memories/p.txt")["content"]
    assert run(h, command="str_replace", path="/memories/p.txt", old_str="absent", new_str="x")["is_error"]
    dup = run(h, command="str_replace", path="/memories/p.txt", old_str="size: big", new_str="size: small")
    assert dup["is_error"] and "Multiple occurrences" in dup["content"]


def test_insert_at_line_and_bad_line(h):
    run(h, command="create", path="/memories/t.txt", file_text="a\nb")
    assert not run(h, command="insert", path="/memories/t.txt", insert_line=1, insert_text="mid")["is_error"]
    body = run(h, command="view", path="/memories/t.txt")["content"]
    rows = [l.split("\t")[1] for l in body.split("\n")[1:]]
    assert rows == ["a", "mid", "b"]
    assert run(h, command="insert", path="/memories/t.txt", insert_line=99, insert_text="x")["is_error"]


def test_rename_and_delete(h):
    run(h, command="create", path="/memories/d.txt", file_text="x")
    assert not run(h, command="rename", old_path="/memories/d.txt", new_path="/memories/f.txt")["is_error"]
    assert run(h, command="view", path="/memories/d.txt")["is_error"]
    run(h, command="create", path="/memories/g.txt", file_text="y")
    assert run(h, command="rename", old_path="/memories/f.txt", new_path="/memories/g.txt")["is_error"]  # no overwrite
    assert not run(h, command="delete", path="/memories/f.txt")["is_error"]
    assert run(h, command="delete", path="/memories/f.txt")["is_error"]


def test_the_memory_root_cannot_be_deleted_or_renamed(h):
    assert run(h, command="delete", path="/memories")["is_error"]
    assert run(h, command="rename", old_path="/memories", new_path="/memories/x")["is_error"]


@pytest.mark.parametrize("path", [
    "/memories/../../secrets.env",
    "/memories/sub/../../outside.txt",
    "/memories/%2e%2e/%2e%2e/secrets.env",
    "/memories/..\\..\\secrets.env",
    "/etc/passwd",
    "/memoriesevil/x.txt",
    "memories/x.txt",
    "/memories/a\x00b",
])
def test_path_traversal_is_refused_for_every_command(h, tmp_path, path):
    secret = tmp_path / "secrets.env"
    secret.write_text("TOKEN=dummy")
    for cmd in ({"command": "view", "path": path},
                {"command": "create", "path": path, "file_text": "pwned"},
                {"command": "delete", "path": path}):
        out = h.handle(cmd)
        assert out["is_error"], cmd
    assert secret.read_text() == "TOKEN=dummy"
    assert not (tmp_path / "outside.txt").exists()


def test_symlink_inside_the_store_cannot_escape(h, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("classified")
    link = tmp_path / "store" / "link"
    os.symlink(str(outside), str(link))
    out = run(h, command="view", path="/memories/link/secret.txt")
    assert out["is_error"] and "classified" not in out["content"]


def test_file_size_cap(tmp_path):
    small = mh.MemoryToolHandler(str(tmp_path / "s"), max_file_chars=50)
    assert small.handle({"command": "create", "path": "/memories/big.txt", "file_text": "x" * 51})["is_error"]
    assert not small.handle({"command": "create", "path": "/memories/ok.txt", "file_text": "x" * 50})["is_error"]


def test_unknown_command_is_an_error_result_not_an_exception(h):
    assert h.handle({"command": "chmod", "path": "/memories/x"})["is_error"]
    assert h.handle({})["is_error"]
