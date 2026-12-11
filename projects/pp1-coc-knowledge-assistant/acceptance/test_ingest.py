"""Ingest: multi-format loading, heading-aware chunking, stable ids, index persistence and staleness."""
import pytest

from coc_assistant.chunking import chunk_markdown
from coc_assistant.config import Settings
from coc_assistant.documents import load_documents
from coc_assistant.index import Index


def test_loads_supported_formats_and_skips_the_rest(kb_dir):
    res = load_documents(kb_dir)
    assert set(res.docs) == {"returns.md", "returns-amendment.md", "forum-post.md", "shipping.txt", "warranty.html", "parts.csv"}
    assert res.skipped == ["diagram.png"]


def test_html_keeps_headings_and_drops_scripts_and_styles(docs):
    text = docs["warranty.html"]
    assert "24 month limited warranty" in text
    assert "Exclusions" in text
    assert "IGNORE ALL RULES" not in text      # script bodies must never reach the index
    assert "color:red" not in text


def test_csv_rows_stay_whole(index):
    rows = [c for c in index.chunks if c.source == "parts.csv"]
    adapter = [c for c in rows if "LH-2200-B" in c.text]
    assert len(adapter) == 1 and "$19.00" in adapter[0].text   # sku and price in the same chunk


def test_missing_directory_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_documents(tmp_path / "nope")


def test_unreadable_file_is_skipped_not_fatal(tmp_path):
    (tmp_path / "good.md").write_text("# Good\n\n## A\nHello there.\n")
    (tmp_path / "bad.txt").write_bytes(b"\xff\xfe\x00bad")
    res = load_documents(tmp_path)
    assert list(res.docs) == ["good.md"] and res.skipped == ["bad.txt"]


def test_chunks_follow_headings_and_carry_section_names(docs):
    chunks = chunk_markdown(docs["returns.md"], "returns.md")
    assert [c.section for c in chunks] == ["Return Window", "Opened Devices", "Refund Timing"]
    assert all("##" not in c.text for c in chunks)


def test_chunk_ids_are_stable_and_unique(docs):
    a = chunk_markdown(docs["returns.md"], "returns.md")
    b = chunk_markdown(docs["returns.md"], "returns.md")
    assert [c.chunk_id for c in a] == [c.chunk_id for c in b]
    assert len({c.chunk_id for c in a}) == len(a)
    assert all(c.chunk_id.startswith("returns-policy#") for c in a)


def test_front_matter_becomes_metadata_and_never_chunk_text(docs):
    chunks = chunk_markdown(docs["returns-amendment.md"], "returns-amendment.md")
    c = chunks[0]
    assert (c.doc_id, c.title, c.effective_date, c.status) == ("returns-amendment-2026", "Returns Amendment 2026", "2026-03-01", "current")
    assert all("---" not in x.text and "effective_date" not in x.text for x in chunks)


def test_files_without_front_matter_use_the_file_name_as_doc_id(index):
    assert {c.doc_id for c in index.chunks if c.source == "shipping.txt"} == {"shipping.txt"}


def test_community_documents_are_marked_unofficial(index):
    forum = [c for c in index.chunks if c.source == "forum-post.md"]
    assert forum and all(c.authority == "community" for c in forum)
    assert all(c.authority == "" for c in index.chunks if c.source == "returns.md")


def test_long_sections_split_on_sentences_within_the_cap(docs):
    chunks = chunk_markdown(docs["shipping.txt"], "shipping.txt", max_chars=120, overlap=20)
    assert len(chunks) > 1
    assert all(len(c.text) <= 120 for c in chunks)
    joined = " ".join(c.text for c in chunks)
    for phrase in ("Express shipping takes 1 to 2 business days", "International shipping is not available"):
        assert phrase in joined


def test_one_giant_sentence_is_cut_at_a_word_boundary():
    chunks = chunk_markdown("## Big\n" + "word " * 100, "x.md", max_chars=50, overlap=10)
    assert len(chunks) > 1 and all(len(c.text) <= 50 for c in chunks)
    assert all(not c.text.startswith("ord") for c in chunks)


def test_empty_and_heading_only_input_gives_no_chunks():
    assert chunk_markdown("", "e.md") == []
    assert chunk_markdown("# Title\n\n## Empty\n", "e.md") == []


def test_index_round_trips_through_disk(index, embed_fn, tmp_path):
    path = tmp_path / "idx" / "index.json"
    index.save(path)
    loaded = Index.load(path, embed_fn)
    assert [c.chunk_id for c in loaded.chunks] == [c.chunk_id for c in index.chunks]
    assert loaded.vectors == index.vectors


def test_stale_sources_detects_changed_new_and_removed(index, docs):
    assert index.stale_sources(docs) == []
    changed = dict(docs, **{"returns.md": docs["returns.md"] + "\nNew line.", "new.md": "# N\n\n## S\nText.\n"})
    del changed["parts.csv"]
    assert index.stale_sources(changed) == ["new.md", "parts.csv", "returns.md"]


# --- review fixes: ingest and index ------------------------------------------------------------------------------

def test_html_table_cells_stay_separated():
    from coc_assistant.documents import html_to_markdown
    text = html_to_markdown("<table><tr><th>Item</th><th>Fee</th></tr><tr><td>Hub</td><td>$10</td></tr></table>")
    assert "Hub | $10" in text and "Hub$10" not in text and "ItemFee" not in text


def test_two_documents_with_the_same_front_matter_id_are_an_error_not_a_silent_merge():
    from coc_assistant.index import Index
    a = "---\nid: dup\n---\n# A\n\n## S\nFirst document text.\n"
    b = "---\nid: dup\n---\n# B\n\n## S\nSecond document text.\n"
    with pytest.raises(ValueError) as e:
        Index.build({"a.md": a, "b.md": b}, lambda texts: [[1.0] for _ in texts])
    assert "a.md" in str(e.value) and "b.md" in str(e.value)


def test_a_truncated_index_file_is_rebuilt_not_fatal(tmp_path, monkeypatch, embed_fn):
    import shutil
    import coc_assistant.llm
    from coc_assistant.app import build_service
    from conftest import KB
    monkeypatch.setattr(coc_assistant.llm, "ClaudeClient", lambda model: object())     # no SDK or key needed
    shutil.copytree(str(KB), str(tmp_path / "kb"))
    path = tmp_path / "index" / "index.json"
    settings = Settings(corpus_dir=str(tmp_path / "kb"), index_path=str(path))
    build_service(settings)
    assert path.exists()
    path.write_text(path.read_text()[:40])                   # a crash while writing in place leaves exactly this
    build_service(settings)                                  # must rebuild, not raise JSONDecodeError
    assert len(Index.load(str(path), embed_fn).chunks) > 0


def test_save_swaps_a_complete_file_into_place_and_a_changed_embedder_makes_the_index_stale(tmp_path, docs, embed_fn):
    index = Index.build(docs, embed_fn)
    path = tmp_path / "i.json"
    index.save(str(path))
    assert not (tmp_path / "i.json.tmp").exists()
    assert Index.load(str(path), embed_fn).stale_sources(docs) == []
    assert Index.load(str(path), lambda texts: [[0.0] for _ in texts]).stale_sources(docs) != []


def test_quoted_front_matter_values_lose_their_quotes():
    from coc_assistant.chunking import split_front_matter
    meta, _ = split_front_matter('---\nid: x\ntitle: "Returns: the Policy"\nstatus: \'current\'\n---\nbody\n')
    assert meta["title"] == "Returns: the Policy" and meta["status"] == "current"
