"""Lab 4 acceptance tests: Grep/Glob/Read-style search tools for agentic search over a document folder.

Contract: rag/search_tools.py
  class ToolError(Exception)
  list_files(root, pattern="*.md") -> list[str]                    sorted relative paths
  search_files(root, pattern, glob="*.md", max_results=20) -> dict  {"matches": [{"path","line","text"}], "truncated": bool}
      `pattern` is a case-insensitive regular expression
  read_file(root, path, start=1, end=None, max_lines=200) -> str    numbered lines "N: text"
Paths stay inside `root`. These mirror the Search and File-operations categories in
https://code.claude.com/docs/en/how-claude-code-works#tools but run as your own tools.
"""
import pytest

from rag.search_tools import ToolError, list_files, read_file, search_files


def test_list_files(corpus_dir):
    assert list_files(corpus_dir) == ["payment_policy.md", "returns_policy.md", "shipping_policy.md"]
    assert list_files(corpus_dir, "ship*.md") == ["shipping_policy.md"]


def test_search_finds_lines_with_path_and_line_number(corpus_dir):
    res = search_files(corpus_dir, r"installments?")
    assert res["truncated"] is False
    hit = next(m for m in res["matches"] if "interest-free" in m["text"])
    assert hit["path"] == "payment_policy.md"
    assert isinstance(hit["line"], int) and hit["line"] > 0


def test_search_is_case_insensitive_and_limits_results(corpus_dir):
    res = search_files(corpus_dir, "REFUND", max_results=2)
    assert len(res["matches"]) == 2
    assert res["truncated"] is True


def test_search_glob_narrows_the_files(corpus_dir):
    res = search_files(corpus_dir, "business days", glob="ship*.md")
    assert {m["path"] for m in res["matches"]} == {"shipping_policy.md"}


def test_bad_regex_returns_an_instructive_error(corpus_dir):
    with pytest.raises(ToolError) as e:
        search_files(corpus_dir, "([unclosed")
    assert "regular expression" in str(e.value).lower()


def test_read_file_ranges_and_numbering(corpus_dir):
    out = read_file(corpus_dir, "payment_policy.md", start=5, end=6)
    lines = out.splitlines()
    assert lines[0].startswith("5: ")
    assert len(lines) == 2


def test_read_file_caps_output_and_says_it_was_cut(corpus_dir):
    # R-M01-19: replaced the old assertion that exactly 3 lines come back. A cut with no notice lets the model
    # take part of a file for the whole file, so the cap now ends with a line telling it where to continue.
    out = read_file(corpus_dir, "returns_policy.md", max_lines=3)
    lines = out.splitlines()
    assert [l.split(":")[0] for l in lines[:3]] == ["1", "2", "3"]
    assert lines[3].startswith("... (") and "start=4" in lines[3] and len(lines) == 4


@pytest.mark.parametrize("bad", ["../conftest.py", "/etc/passwd", "sub/../../conftest.py"])
def test_paths_cannot_escape_the_root(corpus_dir, bad):
    with pytest.raises(ToolError):
        read_file(corpus_dir, bad)


def test_missing_file_error_lists_what_exists(corpus_dir):
    with pytest.raises(ToolError) as e:
        read_file(corpus_dir, "nope.md")
    assert "returns_policy.md" in str(e.value)


# --- review fixes: every file tool resolves and contains its paths (P6) ---

@pytest.fixture
def kb(tmp_path):
    root = tmp_path / "kb"
    root.mkdir()
    (root / "a.md").write_text("hello\nworld\nthree\nfour\nfive\n")
    (tmp_path / "secret.md").write_text("TOP SECRET password=hunter2\n")
    return root


@pytest.mark.parametrize("glob", ["../*.md", "../*", "sub/../../*.md", "/etc/*"])
def test_a_glob_cannot_leave_the_root(kb, glob):
    # R-M01-17: search_files and list_files took the glob straight into rglob and read a file one level up.
    with pytest.raises(ToolError):
        search_files(kb, "secret", glob=glob)
    with pytest.raises(ToolError):
        list_files(kb, glob)


def test_a_symlink_to_a_file_outside_is_not_listed_searched_or_read(kb):
    (kb / "link.md").symlink_to(kb.parent / "secret.md")
    assert "link.md" not in list_files(kb)
    assert search_files(kb, "secret")["matches"] == []
    with pytest.raises(ToolError):
        read_file(kb, "link.md")


def test_a_symlinked_folder_pointing_outside_is_not_followed(kb):
    outside = kb.parent / "other"
    outside.mkdir()
    (outside / "x.md").write_text("secret inside other\n")
    (kb / "dir").symlink_to(outside, target_is_directory=True)
    assert list_files(kb) == ["a.md"]
    assert search_files(kb, "secret")["matches"] == []


def test_a_symlink_that_stays_inside_the_root_still_works(kb):
    (kb / "alias.md").symlink_to(kb / "a.md")
    assert "a.md" in list_files(kb)
    assert read_file(kb, "alias.md").startswith("1: hello")


def test_all_four_tools_agree_about_the_secret(kb):
    # the same outside file is refused by every entry point, not only by read_file
    for call in (lambda: read_file(kb, "../secret.md"),
                 lambda: search_files(kb, "secret", glob="../secret.md"),
                 lambda: list_files(kb, "../secret.md")):
        with pytest.raises(ToolError):
            call()


def test_a_catastrophic_pattern_is_refused_quickly(kb):
    import time
    (kb / "evil.md").write_text("a" * 28 + "!\n")
    t = time.monotonic()
    with pytest.raises(ToolError):
        search_files(kb, "(a+)+$")
    assert time.monotonic() - t < 1.0


def test_an_overlong_pattern_is_refused(kb):
    with pytest.raises(ToolError):
        search_files(kb, "a" * 201)


@pytest.mark.parametrize("kw", [{"start": 0}, {"start": -2}, {"start": 3, "end": 2}, {"start": "1"}, {"max_lines": 0}])
def test_read_file_ranges_are_validated(kb, kw):
    with pytest.raises(ToolError):
        read_file(kb, "a.md", **kw)


def test_read_file_rejects_a_nul_byte_and_non_markdown_files(kb):
    (kb / "x.txt").write_text("not md")
    with pytest.raises(ToolError):
        read_file(kb, "a\0.md")
    with pytest.raises(ToolError):
        read_file(kb, "x.txt")


# ---- round 2 (R2-lessons-m0-m1-01, 06, 13) ----

@pytest.mark.parametrize("pattern", ["((a+))+$", "(a|aa)*$", "(?:a+)+$", ".*.*.*.*.*=", "a*a*a*a*b"])
def test_hidden_and_polynomial_regex_shapes_are_refused_or_fast(kb, pattern):
    import time
    (kb / "evil.md").write_text("a" * 1999 + "\n" + "a" * 30 + "!\n")
    t = time.monotonic()
    try:
        search_files(kb, pattern)
    except ToolError:
        pass
    assert time.monotonic() - t < 2.0


def test_a_benign_pattern_with_a_few_repeats_still_works(kb):
    (kb / "b.md").write_text("The refund window is 30 days.\n")
    assert search_files(kb, r"refund.*\d+\s+days")["matches"][0]["path"] == "b.md"


def test_list_and_search_only_see_markdown_files(kb):
    (kb / ".env").write_text("API_KEY=sk-secret\n")
    (kb / "notes.txt").write_text("api_key=hunter2\n")
    assert list_files(kb, "*") == ["a.md"]
    assert search_files(kb, "key", "*")["matches"] == []


def test_read_file_cuts_a_huge_line_and_refuses_a_huge_file(kb):
    from rag import search_tools
    (kb / "wide.md").write_text("x" * 5000 + "\n")
    out = read_file(kb, "wide.md")
    assert len(out) < 400 and "line cut" in out
    (kb / "big.md").write_text("y" * (search_tools.MAX_FILE_BYTES + 1))
    with pytest.raises(ToolError):
        read_file(kb, "big.md")
