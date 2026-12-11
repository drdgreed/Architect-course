"""CU-1.5 acceptance tests: assemble a prompt and check citations at the end of a tiny pipeline. Offline."""
import os

from pipeline_given import build_index, ingest, retrieve
from tinyrag import assemble, check_citations
from toy_embed import toy_embed

CORPUS = os.path.join(os.environ["CU_DATA_DIR"], "mini_corpus")
HITS = [
    {"source": "returns.md", "section": "Window", "text": "Items can be returned within 30 days."},
    {"source": "shipping.md", "section": "Express", "text": "Express costs 15 dollars."},
]


def test_assemble_labels_every_chunk_with_source_and_section():
    p = assemble("How long?", HITS)
    assert "[source: returns.md § Window]" in p
    assert "[source: shipping.md § Express]" in p


def test_assemble_puts_chunk_text_under_its_own_label_in_order():
    p = assemble("How long?", HITS)
    assert p.index("[source: returns.md § Window]") < p.index("within 30 days") < p.index("[source: shipping.md § Express]")


def test_assemble_ends_with_the_question_after_the_context():
    p = assemble("How long?", HITS)
    assert p.rstrip().endswith("QUESTION: How long?")
    assert p.index("within 30 days") < p.index("QUESTION:")


def test_assemble_tells_the_model_to_use_only_the_context_and_gives_it_a_way_out():
    p = assemble("x", HITS)
    assert "ONLY" in p and "I don't have that information." in p


def test_assemble_with_no_hits_still_gives_the_way_out():
    p = assemble("x", [])
    assert "I don't have that information." in p and p.rstrip().endswith("QUESTION: x")


def test_check_citations_separates_known_from_unknown():
    answer = ("Returns take 30 days [source: returns.md § Window]. "
              "Express costs 15 dollars [source: shipping.md § Express]. "
              "Gift cards are fine [source: payment.md § Methods].")
    out = check_citations(answer, HITS)
    assert out["cited"] == [("returns.md", "Window"), ("shipping.md", "Express"), ("payment.md", "Methods")]
    assert out["unknown"] == [("payment.md", "Methods")]


def test_check_citations_counts_a_repeat_once():
    a = "A [source: returns.md § Window]. B [source: returns.md § Window]."
    assert check_citations(a, HITS)["cited"] == [("returns.md", "Window")]


def test_check_citations_on_an_answer_with_no_citation_is_empty_not_an_error():
    assert check_citations("No citations here.", HITS) == {"cited": [], "unknown": []}


def test_a_right_file_with_a_wrong_section_is_unknown():
    out = check_citations("x [source: returns.md § Electronics]", HITS)
    assert out["unknown"] == [("returns.md", "Electronics")]


def test_end_to_end_on_the_tiny_corpus_with_a_scripted_model():
    docs = ingest(CORPUS)
    index = build_index(docs, toy_embed)
    hits = retrieve(index, "Can I split a big order into installments?", toy_embed, k=2)
    prompt = assemble("Can I split a big order into installments?", hits)
    assert "[source: payment.md § Installments]" in prompt
    scripted_answer = "Yes, over 200 dollars [source: payment.md § Installments]."
    out = check_citations(scripted_answer, hits)
    assert out["unknown"] == [] and out["cited"] == [("payment.md", "Installments")]


# R-LA-35: the provided helpers agree with each other.
def test_chunk_keeps_text_before_the_first_section_heading():
    from pipeline_given import chunk
    got = chunk("a.md", "# Title\nIntro words here.\n\n## First\nBody one.\n")
    assert [c["section"] for c in got] == ["Introduction", "First"]
    assert got[0]["text"] == "Intro words here."


def test_toy_embedder_maps_a_plural_synonym_like_its_singular():
    assert toy_embed(["reimbursements"]) == toy_embed(["reimbursement"]) == toy_embed(["refund"])
