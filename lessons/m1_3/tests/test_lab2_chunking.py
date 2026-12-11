"""Lab 2 acceptance tests: structure-aware chunking with a size cap and overlap.

Contract: rag/chunking.py
  Chunk(source, section, text, start)     a dataclass; `start` is the character offset of the text in the document
  chunk_markdown(text, source, max_chars=400, overlap=60) -> list[Chunk]
Rules: split on '## ' headings first; a section that fits in max_chars is one chunk; a longer section is split at
sentence boundaries, never inside a word, and consecutive pieces share about `overlap` characters of context.
The heading text goes in `section`, not in `text`.
"""
import re

from rag.chunking import chunk_markdown

LONG = ("## Policy\n" + " ".join("Sentence number %d states a rule about returns and refunds." % i for i in range(30)))


def test_one_chunk_per_short_section_with_metadata(docs):
    chunks = chunk_markdown(docs["returns_policy.md"], "returns_policy.md", max_chars=400)
    assert [c.section for c in chunks] == ["General Returns", "Damaged Items", "Electronics"]
    assert all(c.source == "returns_policy.md" for c in chunks)
    assert "within 30 days" in chunks[0].text
    assert not any(c.text.lstrip().startswith("#") for c in chunks)


def test_long_sections_are_split_under_the_cap():
    chunks = chunk_markdown(LONG, "x.md", max_chars=200, overlap=40)
    assert len(chunks) > 3
    assert all(len(c.text) <= 200 for c in chunks)
    assert all(c.section == "Policy" for c in chunks)


def test_no_sentence_is_lost_and_none_is_cut_mid_word():
    chunks = chunk_markdown(LONG, "x.md", max_chars=200, overlap=40)
    joined = " ".join(c.text for c in chunks)
    for i in range(30):
        assert "Sentence number %d states" % i in joined
    for c in chunks:
        assert not re.search(r"\b[A-Za-z]$", c.text) or c.text.rstrip().endswith((".", "s", "n", "e", "d", "t", "g"))
        assert c.text == c.text.strip()


def test_consecutive_pieces_overlap():
    chunks = chunk_markdown(LONG, "x.md", max_chars=200, overlap=40)
    for a, b in zip(chunks, chunks[1:]):
        tail = a.text[-40:]
        shared = [w for w in b.text[:80].split() if w in tail.split()]
        assert shared, "chunk %r and the next one share no overlap" % a.text[-30:]


def test_start_offsets_point_into_the_document():
    doc = LONG
    for c in chunk_markdown(doc, "x.md", max_chars=200, overlap=40):
        assert doc[c.start:c.start + len(c.text)] == c.text


def test_deterministic_and_handles_text_without_headings():
    a = chunk_markdown("Plain text. Two sentences.", "n.md")
    b = chunk_markdown("Plain text. Two sentences.", "n.md")
    assert a == b and len(a) == 1 and a[0].section == ""


def tokens(text):
    return set(text.split())


def test_text_before_the_first_heading_is_not_dropped():
    # R-M01-20: an introduction under the # title was lost from the index with no warning.
    doc = "# T\nIntro paragraph with a vital fact: returns need receipt.\n\n## A\nBody A.\n"
    chunks = chunk_markdown(doc, "x.md")
    assert any("vital fact" in c.text for c in chunks)
    assert [c.section for c in chunks] == ["T", "A"]
    assert all(doc[c.start:c.start + len(c.text)] == c.text for c in chunks)


def test_a_bare_title_before_the_first_heading_is_not_a_chunk():
    assert [c.section for c in chunk_markdown("# Title\n\n## A\nBody.\n", "x.md")] == ["A"]


NUMERIC = ("## Prices\n" + " ".join(
    "Item %d costs $%d.99 regardless of order size, e.g. a small parcel is %d.5 percent cheaper." % (i, i + 3, i)
    for i in range(25)))


def test_a_price_or_abbreviation_is_never_split_across_chunks():
    # R-M01-21: the splitter cut "$14.99" into "$14." and "99 ..." and "e.g." into "e.g." and "g. ...".
    for c in chunk_markdown(NUMERIC, "x.md", max_chars=150, overlap=40):
        assert not c.text.startswith(("99", "g.", "5 percent")), c.text[:20]
        words = c.text.split()
        assert words[0] in NUMERIC.split() and words[-1] in NUMERIC.split()


def test_every_chunk_starts_and_ends_on_a_whole_word_of_the_source():
    # replaces nothing: the older mid-word assertion above is satisfied by almost any chunk, this one is not
    src = tokens(LONG)
    for c in chunk_markdown(LONG, "x.md", max_chars=200, overlap=40):
        assert c.text.split()[0] in src and c.text.split()[-1] in src


def test_offsets_hold_for_one_very_long_sentence_and_for_number_heavy_text():
    # R-M01-22: after cutting a sentence longer than max_chars the offset was one character early.
    one = "## S\n" + " ".join("word%d" % i for i in range(120)) + "."
    for doc, cap in ((one, 100), (NUMERIC, 150)):
        chunks = chunk_markdown(doc, "x.md", max_chars=cap, overlap=40)
        assert len(chunks) > 3
        for c in chunks:
            assert doc[c.start:c.start + len(c.text)] == c.text
            assert len(c.text) <= cap


def test_a_sentence_that_exactly_fits_the_cap_is_not_split():  # R2-lessons-m0-m1-10
    first = " ".join(["abcd"] * 11) + " abc."
    assert len(first) == 59
    text = "## T\n" + first + " Second sentence is here to push the body over the cap."
    chunks = chunk_markdown(text, "x.md", max_chars=59, overlap=10)
    assert chunks[0].text == first
