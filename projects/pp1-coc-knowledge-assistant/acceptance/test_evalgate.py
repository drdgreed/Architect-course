"""Eval gate: golden loading, metric arithmetic, and a failing build when faithfulness is too low."""

import io
from pathlib import Path
from types import SimpleNamespace
import pytest
from coc_assistant import evalgate


GOLDEN = Path(__file__).parent / "fixtures" / "golden_mini.jsonl"


def chunk(cid, text):
    return SimpleNamespace(chunk_id=cid, text=text)


class StubService:
    def __init__(self, table):
        self.table = table

    def ask_with_context(self, q):
        return self.table[q]


def answered(text, doc_id, cid):
    return {"status": "answered", "answer": text, "citations": [{"chunk_id": cid, "doc_id": doc_id, "source": doc_id + ".md", "section": "S"}],
            "confidence": 0.9, "escalation": None, "model_calls": 1}


REFUSED = {"status": "refused", "answer": "no", "citations": [], "confidence": 0.0, "escalation": None, "model_calls": 0}


RET = chunk("returns-policy#0", "Purchases may be returned within 30 days for a full refund.")


SHIP = chunk("shipping.txt#0", "Standard shipping takes 3 to 5 business days.")


def good_service():
    return StubService({
        "What is the return window?": (answered("Return within 30 days for a full refund.", "returns-policy", "returns-policy#0"), [RET]),
        "How long does standard shipping take?": (answered("Standard shipping takes 3 to 5 business days.", "shipping.txt", "shipping.txt#0"), [SHIP]),
        "What is the weather in Paris today?": (REFUSED, []),
    })


def test_load_golden_reads_the_v02_schema():
    items = evalgate.load_golden(GOLDEN)
    assert [i["id"] for i in items] == ["g1", "g2", "g3"]
    assert items[2]["answerable"] is False and items[0]["supporting"] == ["returns-policy"] and items[1]["alt"] == ["shipping-copy"]


def test_load_golden_rejects_bad_rows(tmp_path):
    bad = ["not json\n", '{"id": "x", "question": "q"}\n', "",
           '{"question": "q", "expected_answer": "a", "supporting_doc_ids": "d", "answerable": true, "category": "c"}\n',
           '{"question": "q", "expected_answer": "a", "supporting_doc_ids": [], "answerable": "yes", "category": "c"}\n']
    for body in bad:
        p = tmp_path / "g.jsonl"
        p.write_text(body)
        with pytest.raises(ValueError):
            evalgate.load_golden(p)


def test_the_real_golden_set_loads_when_present():
    real = Path(__file__).resolve().parent.parent / "eval" / "golden.jsonl"
    if not real.exists():
        pytest.skip("no golden set in this checkout")
    items = evalgate.load_golden(real)
    assert len(items) >= 30 and any(not i["answerable"] for i in items)


def test_perfect_service_scores_one():
    scores, _ = evalgate.evaluate(evalgate.load_golden(GOLDEN), good_service())
    assert scores["faithfulness"] == 1.0 and scores["citation_accuracy"] == 1.0
    assert scores["answer_correctness"] == 1.0 and scores["refusal_accuracy"] == 1.0
    assert evalgate.check_gate(scores, evalgate.DEFAULT_THRESHOLDS) == []


def test_unsupported_claim_lowers_faithfulness():
    svc = good_service()
    svc.table["What is the return window?"] = (answered(
        "Return within 30 days for a full refund. Shipping back is always free worldwide for 90 days.", "returns-policy", "returns-policy#0"), [RET])
    scores, _ = evalgate.evaluate(evalgate.load_golden(GOLDEN), svc)
    assert 0.3 < scores["faithfulness"] < 1.0


def test_answering_an_unanswerable_question_fails_refusal_accuracy():
    svc = good_service()
    svc.table["What is the weather in Paris today?"] = (answered("It is sunny.", "returns-policy", "returns-policy#0"), [RET])
    scores, _ = evalgate.evaluate(evalgate.load_golden(GOLDEN), svc)
    assert scores["refusal_accuracy"] == pytest.approx(2 / 3)
    assert scores["by_category"]["unanswerable"] == 0.0


def test_citing_the_wrong_document_scores_zero_but_an_alt_document_counts():
    svc = good_service()
    svc.table["What is the return window?"] = (answered("Return within 30 days for a full refund.", "legacy-returns", "legacy#0"), [chunk("legacy#0", RET.text)])
    svc.table["How long does standard shipping take?"] = (answered("Standard shipping takes 3 to 5 business days.", "shipping-copy", "copy#0"), [chunk("copy#0", SHIP.text)])
    scores, rows = evalgate.evaluate(evalgate.load_golden(GOLDEN), svc)
    assert [r.get("citation") for r in rows[:2]] == [0.0, 1.0]
    assert scores["citation_accuracy"] == 0.5


def test_refusing_an_answerable_question_scores_zero_on_citation_and_correctness():
    svc = good_service()
    svc.table["How long does standard shipping take?"] = (REFUSED, [])
    scores, _ = evalgate.evaluate(evalgate.load_golden(GOLDEN), svc)
    assert scores["citation_accuracy"] == 0.5 and scores["answer_correctness"] == 0.5


def test_answer_correctness_checks_figures_not_wording():
    assert evalgate.answer_correctness("$15 restocking fee.", "The fee is $15.") == 1.0
    assert evalgate.answer_correctness("$15 restocking fee.", "The fee is $10.") == 0.0
    assert evalgate.answer_correctness("Hold the reset button.", "Press and hold the reset button.") == 1.0


def test_gate_names_every_failing_metric_and_a_missing_one():
    out = evalgate.check_gate({"faithfulness": 0.5, "citation_accuracy": 0.9},
                              {"faithfulness": 0.8, "citation_accuracy": 0.8, "answer_correctness": 0.7})
    assert len(out) == 2 and "faithfulness" in out[0] and "answer_correctness" in out[1]


def test_main_exits_zero_on_a_passing_run_and_one_below_threshold():
    buf = io.StringIO()
    assert evalgate.main(["--golden", str(GOLDEN), "--min-items", "3"], service=good_service(), out=buf) == 0
    bad = good_service()
    bad.table["What is the return window?"] = (answered(
        "Return within 30 days for a full refund. Free gifts ship worldwide.", "returns-policy", "returns-policy#0"), [RET])
    buf = io.StringIO()
    code = evalgate.main(["--golden", str(GOLDEN), "--min-items", "3", "--faithfulness-min", "0.99"], service=bad, out=buf)
    assert code == 1 and "GATE FAILED" in buf.getvalue()


def test_main_fails_a_golden_set_that_is_too_small():
    buf = io.StringIO()
    assert evalgate.main(["--golden", str(GOLDEN)], service=good_service(), out=buf) == 1
    assert "minimum is 30" in buf.getvalue()


def _item(supporting, alt=(), answerable=True):
    return {"supporting": list(supporting), "alt": list(alt), "answerable": answerable}


def _cites(*docs):
    return {"citations": [{"doc_id": d, "chunk_id": d + "#0"} for d in docs]}


def test_one_alternate_cannot_cover_every_document_of_a_multi_document_item():
    item = _item(["returns-policy", "warranty-policy"], ["returns-policy-agent-card"])
    assert evalgate.citation_accuracy(item, _cites("returns-policy-agent-card")) == 0.0      # alt_doc_ids ignored here
    assert evalgate.citation_accuracy(item, _cites("returns-policy")) == 0.5
    assert evalgate.citation_accuracy(item, _cites("returns-policy", "warranty-policy")) == 1.0


def test_an_alternate_still_stands_in_for_the_one_document_of_a_single_document_item():
    item = _item(["returns-policy"], ["returns-policy-agent-card"])
    assert evalgate.citation_accuracy(item, _cites("returns-policy-agent-card")) == 1.0
    assert evalgate.citation_accuracy(item, _cites("legacy")) == 0.0
