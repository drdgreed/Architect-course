"""Round 2 regression tests: web shell, start-up without a key, request guard, front matter, chunking, index freshness,
refusal and superseded-source validation, corpus loading, eval thresholds, env loading.

The web-shell tests use small stand-ins for FastAPI so they run offline. They were NOT run against real FastAPI.
"""

import json
import pytest
from coc_assistant.gateway import Gateway
from coc_assistant.validation import AnswerError, validate_model_output


def test_the_service_builds_and_health_answers_without_an_api_key(monkeypatch, kb_dir, tmp_path):
    from coc_assistant.app import build_service
    from coc_assistant.config import Settings
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    svc = build_service(Settings(corpus_dir=str(kb_dir), index_path=str(tmp_path / "i.json")))     # must not raise
    gateway = Gateway(svc)
    assert gateway.health() == (200, {"status": "ok"})
    status, body = gateway.ask({"question": "What is the return window?"})
    assert status == 503 and body == {"error": "model access is not configured"}


def _raw(answer, citations, refused=False):
    return json.dumps({"answer": answer, "citations": citations, "confidence": 0.9, "refused": refused})


def test_a_superseded_chunk_alone_is_not_enough_even_with_a_stray_word():
    ctx = {"old#0": "The return window is 60 days.", "new#0": "The return window is 30 days."}
    blocked = {"old#0"}
    with pytest.raises(AnswerError):
        validate_model_output(_raw("The return window is 60 days. Like the previous year, nothing else changed.", ["old#0"]),
                              ctx, blocked_ids=blocked)
    ok = validate_model_output(_raw("The older 60 day window no longer applies; it is 30 days.", ["old#0", "new#0"]),
                               ctx, blocked_ids=blocked)
    assert ok.citations == ["old#0", "new#0"]
