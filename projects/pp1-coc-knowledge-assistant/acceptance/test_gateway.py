"""API behaviour through the framework-independent gateway, plus the web shell when FastAPI is installed."""
import importlib.util

import pytest

from coc_assistant.budget import BudgetExceeded
from coc_assistant.config import Settings
from coc_assistant.gateway import Gateway
from coc_assistant.llm import ClaudeClient, LLMConfigError


class Svc:
    def __init__(self, result=None, exc=None):
        self.result, self.exc, self.asked = result, exc, []

    def ask(self, q):
        self.asked.append(q)
        if self.exc:
            raise self.exc
        return self.result or {"status": "answered", "answer": "x", "citations": [], "confidence": 0.5,
                               "escalation": None, "model_calls": 1}


def test_health_is_200():
    assert Gateway(Svc()).health() == (200, {"status": "ok"})


def test_valid_question_is_trimmed_and_answered():
    svc = Svc()
    status, body = Gateway(svc).ask({"question": "  hello?  "})
    assert status == 200 and body["status"] == "answered" and svc.asked == ["hello?"]


@pytest.mark.parametrize("body", [None, [], "q", {}, {"question": 5}, {"question": ""}, {"question": "   "}, {"question": "x" * 1001}])
def test_bad_input_is_400_and_never_reaches_the_model(body):
    svc = Svc()
    assert Gateway(svc, max_question_chars=1000).ask(body)[0] == 400 and svc.asked == []


def test_api_key_is_enforced_when_set():
    gw = Gateway(Svc(), api_key="s3cret")
    assert gw.ask({"question": "hi"})[0] == 401
    assert gw.ask({"question": "hi"}, "Bearer wrong")[0] == 401
    assert gw.ask({"question": "hi"}, "s3cret")[0] == 401           # scheme required
    assert gw.ask({"question": "hi"}, "Bearer s3cret")[0] == 200


def test_spend_cap_maps_to_503_and_other_failures_to_502_without_internals():
    assert Gateway(Svc(exc=BudgetExceeded("cap"))).ask({"question": "hi"})[0] == 503
    status, body = Gateway(Svc(exc=RuntimeError("secret path /etc/x"))).ask({"question": "hi"})
    assert status == 502 and "/etc/x" not in str(body)


def test_settings_defaults_and_overrides():
    s = Settings.from_env({})
    assert s.max_model_calls >= 1 and s.spend_cap_usd > 0 and 0 < s.min_relevance < 1 and s.api_key is None
    s = Settings.from_env({"MAX_MODEL_CALLS_PER_QUESTION": "3", "SPEND_CAP_USD": "1.5", "SERVICE_API_KEY": "k", "CLAUDE_MODEL": "m1"})
    assert (s.max_model_calls, s.spend_cap_usd, s.api_key, s.model, s.judge_model) == (3, 1.5, "k", "m1", "m1")


@pytest.mark.parametrize("env", [
    {"SPEND_CAP_USD": "-1"}, {"MAX_MODEL_CALLS_PER_QUESTION": "0"}, {"TOP_K": "many"},
    # P1: nan and inf parse as floats and defeat every comparison; the cap and the floors must reject them
    {"SPEND_CAP_USD": "nan"}, {"SPEND_CAP_USD": "inf"}, {"SPEND_CAP_USD": "-inf"}, {"SPEND_CAP_USD": "1e999"},
    {"SPEND_CAP_USD": "1.005"}, {"SPEND_CAP_USD": "1000000"}, {"SPEND_CAP_USD": "true"},
    {"MIN_RELEVANCE": "nan"}, {"MIN_RELEVANCE": "1.5"}, {"MIN_RELEVANCE": "-0.1"},
    {"MIN_SCORE": "nan"}, {"MIN_SCORE": "inf"}, {"MIN_SCORE": "5"},
    {"PRICE_IN_PER_MTOK": "nan"}, {"PRICE_OUT_PER_MTOK": "nan"}, {"PRICE_OUT_PER_MTOK": "inf"},
    {"TOP_K": "2.5"}, {"MAX_OUTPUT_TOKENS": "nan"}, {"MAX_MODEL_CALLS_PER_QUESTION": "500"}, {"MAX_QUESTION_CHARS": "inf"},
])
def test_bad_settings_fail_at_start_up(env):
    with pytest.raises(ValueError):
        Settings.from_env(env)


def test_claude_client_uses_the_injected_sdk_client_and_sends_no_temperature():
    seen = {}

    class Msgs:
        def create(self, **kw):
            seen.update(kw)
            block = type("B", (), {"type": "text", "text": "hi"})()
            return type("R", (), {"content": [block], "usage": type("U", (), {"input_tokens": 7, "output_tokens": 3})()})()

    res = ClaudeClient("some-model", client=type("C", (), {"messages": Msgs()})()).complete("sys", "user", 50)
    assert (res.text, res.input_tokens, res.output_tokens) == ("hi", 7, 3)
    assert seen["model"] == "some-model" and seen["system"] == "sys" and seen["max_tokens"] == 50
    assert "temperature" not in seen


def test_claude_client_without_a_key_fails_clearly_when_a_call_is_made_not_when_it_is_built():
    # Round 2: this test used to expect the constructor to raise, which killed the container at start-up so /health
    # never answered. The key is needed only for a model call; the gateway turns LLMConfigError into a 503.
    client = ClaudeClient("m", env={})
    with pytest.raises(LLMConfigError):
        client.complete("s", "u")


def test_ui_page_is_static_and_holds_no_secret():
    from coc_assistant.app import UI_HTML
    assert "<form" in UI_HTML and "/ask" in UI_HTML and "sk-" not in UI_HTML


def test_create_app_is_guarded_and_works_when_fastapi_is_present():
    from coc_assistant.app import create_app
    if importlib.util.find_spec("fastapi") is None:
        with pytest.raises(RuntimeError):
            create_app(Gateway(Svc()))
        return
    from fastapi.testclient import TestClient
    client = TestClient(create_app(Gateway(Svc(), api_key="k")))
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert client.post("/ask", json={"question": "hi"}).status_code == 401
    assert client.post("/ask", json={"question": "hi"}, headers={"Authorization": "Bearer k"}).status_code == 200
    assert client.post("/ask", content=b"not json", headers={"Authorization": "Bearer k"}).status_code == 400


def test_valid_floats_and_whole_cents_are_accepted():
    s = Settings.from_env({"SPEND_CAP_USD": " 2.50 ", "MIN_RELEVANCE": "0.4", "MIN_SCORE": "0.5", "TOP_K": "6"})
    assert (s.spend_cap_usd, s.min_relevance, s.min_score, s.top_k) == (2.5, 0.4, 0.5, 6)


def test_a_failing_service_is_logged_once_and_the_response_stays_generic(caplog):
    import logging
    secret_question = "my private question about order 5501"
    with caplog.at_level(logging.ERROR):
        status, body = Gateway(Svc(exc=KeyError("chunk"))).ask({"question": secret_question})
    assert status == 502 and "KeyError" not in str(body) and "chunk" not in str(body)
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1 and errors[0].exc_info is not None
    assert secret_question not in caplog.text


def test_health_is_503_when_the_index_is_empty():
    class Empty(Svc):
        retriever = type("R", (), {"index": type("I", (), {"chunks": []})()})()

    class Full(Svc):
        retriever = type("R", (), {"index": type("I", (), {"chunks": [1]})()})()

    assert Gateway(Empty()).health()[0] == 503
    assert Gateway(Full()).health()[0] == 200


def test_a_request_body_over_the_limit_is_413_and_a_slow_model_does_not_block_health():
    if importlib.util.find_spec("fastapi") is None:
        pytest.skip("FastAPI is not installed")
    import threading
    import time
    from fastapi.testclient import TestClient
    from coc_assistant.app import create_app

    class Slow(Svc):
        def ask(self, q):
            time.sleep(0.6)
            return super().ask(q)

    app = create_app(Gateway(Slow(), max_question_chars=100))
    client = TestClient(app)
    assert client.post("/ask", content=b"x" * 5000).status_code == 413
    done = []
    t = threading.Thread(target=lambda: done.append(client.post("/ask", json={"question": "hi"}).status_code))
    t.start()
    time.sleep(0.1)
    started = time.monotonic()
    assert client.get("/health").status_code == 200
    assert time.monotonic() - started < 0.4                   # answered while the slow /ask was still in flight
    t.join()
    assert done == [200]


def test_the_ask_endpoint_hands_the_blocking_call_to_a_worker_thread():
    # Static check: FastAPI is not installed in the offline pack, so the threaded behaviour above is skipped here.
    import inspect
    from coc_assistant import app
    src = inspect.getsource(app.create_app)
    assert "run_in_threadpool(gateway.ask" in src and "= gateway.ask(" not in src
