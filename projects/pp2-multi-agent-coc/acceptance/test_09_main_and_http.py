"""R7, R8: settings from the environment, the pure HTTP handler, approvals and caps."""
import json

import pytest

from fakes import FakeLLM, plan, route

TOKEN = "t0k3n-for-tests"


def chat(app, customer="C-100", message="hello", key=None):
    from app.main import handle_http

    headers = {"Idempotency-Key": key} if key is not None else {}
    return handle_http(app, "POST", "/chat", json.dumps({"customer_id": customer, "message": message}).encode(), headers)


def pending_id(app):
    """The approval reference a reviewer works from. A customer gets it in the reply text, not as a field."""
    return app.gate.pending()[0]["request_id"]


def http(app, method, path, body=None, token=None):
    from app.main import handle_http

    headers = {"X-Approver-Token": token} if token is not None else {}
    return handle_http(app, method, path, json.dumps(body).encode() if body is not None else b"", headers)


def refund_llm(amount):
    return FakeLLM(route=route("refund_request"), synthesize="Request received.",
                   plan=plan(("order_agent", {"action": "refund", "order_id": "ORD-10001", "amount": amount, "reason": "scratched"})))


# ---- settings -----------------------------------------------------------------------------
def test_settings_defaults_and_overrides():
    from app.main import Settings

    d = Settings.from_env({})
    assert (d.max_turns, d.max_usd, d.process_usd, d.auto_refund_limit) == (8, 0.25, 5.0, 5.0)
    s = Settings.from_env({"COC_MAX_TURNS": "3", "COC_MAX_BUDGET_USD": "0.05", "COC_PROCESS_BUDGET_USD": "1",
                           "COC_REFUND_AUTO_LIMIT": "2.5", "COC_APPROVER_TOKEN": "abc", "COC_PORT": "9001"})
    assert (s.max_turns, s.max_usd, s.process_usd, s.auto_refund_limit, s.approver_token, s.port) == (3, 0.05, 1.0, 2.5, "abc", 9001)


@pytest.mark.parametrize("env", [{"COC_MAX_TURNS": "many"}, {"COC_MAX_TURNS": "0"}, {"COC_MAX_BUDGET_USD": "-1"},
                                 {"COC_MAX_BUDGET_USD": "0"}, {"COC_PROCESS_BUDGET_USD": "free"}, {"COC_PORT": "0"}])
def test_settings_refuse_values_that_would_switch_a_cap_off(env):
    from app.main import Settings

    with pytest.raises(ValueError):
        Settings.from_env(env)


# ---- chat and health ----------------------------------------------------------------------
def test_health_is_open_and_needs_no_model(make_app):
    from app.main import handle_http

    app = make_app(FakeLLM())
    assert handle_http(app, "GET", "/health") == (200, {"status": "ok"})


# D35: this test used to assert that /chat returned intent, escalated, pending_approvals, stop, turns and
# cost_usd. A customer gets the answer and a trace id; the internals are in the trace and the log.
def test_chat_returns_only_the_answer_and_the_trace_id_and_logs_the_internals(make_app, caplog):
    import logging

    spans = []
    app = make_app(FakeLLM(route=route("order_status"), plan=plan(("order_agent", {"action": "list"})), synthesize="Here you go."))
    app.planner.trace_sink = spans.append
    with caplog.at_level(logging.INFO, logger="coc.planner"):
        status, body = chat(app, "C-100", "my orders?")
    assert status == 200 and body["reply"] == "Here you go."
    assert set(body) == {"reply", "trace_id"} and body["trace_id"]
    root = [s for s in spans if s["name"] == "handle"][-1]
    assert root["trace_id"] == body["trace_id"]
    attrs = root["attrs"]
    assert attrs["intent"] == "order_status" and attrs["stop"] == "ok" and attrs["turns"] == 4 and attrs["cost_usd"] > 0
    line = [r.getMessage() for r in caplog.records if r.name == "coc.planner"][-1]
    assert body["trace_id"] in line and "intent=order_status" in line and "stop=ok" in line and "turns=4" in line and "cost_usd=" in line


def test_a_reply_that_hands_off_still_gives_the_ticket_in_the_text_not_in_a_field(make_app):
    app = make_app(FakeLLM(route=route("complaint")))
    status, body = chat(app, "C-100", "this is awful")
    assert status == 200 and set(body) == {"reply", "trace_id"} and "Ticket: TCK-" in body["reply"]


@pytest.mark.parametrize("body", [{}, {"customer_id": "C-1"}, {"message": "hi"}, {"customer_id": "", "message": "hi"},
                                  {"customer_id": "C-1", "message": "   "}, {"customer_id": 5, "message": "hi"}])
def test_chat_rejects_incomplete_bodies_with_422_and_never_calls_the_model(make_app, body):
    llm = FakeLLM()
    status, _ = http(make_app(llm), "POST", "/chat", body)
    assert status == 422 and llm.calls == []


def test_chat_rejects_invalid_json_with_400(make_app):
    from app.main import handle_http

    assert handle_http(make_app(FakeLLM()), "POST", "/chat", b"{nope")[0] == 400


def test_process_spend_cap_returns_429_once_the_total_is_used_up(make_app):
    llm = FakeLLM(in_tok=1_000_000, route=route("order_status"), plan=plan(("order_agent", {"action": "list"})), synthesize="ok")
    app = make_app(llm, process_usd=0.001, max_usd=100.0)
    assert chat(app)[0] == 200
    calls_before = len(llm.calls)
    assert chat(app)[0] == 429 and len(llm.calls) == calls_before


# ---- approvals ----------------------------------------------------------------------------
def test_approval_endpoints_are_closed_when_no_token_is_configured(make_app):
    app = make_app(FakeLLM())
    for token in (None, "", "anything"):
        assert http(app, "GET", "/approvals", token=token)[0] == 403
        assert http(app, "POST", "/approvals/x", {"approved": True, "approver": "Dana"}, token=token)[0] == 403


def test_a_wrong_token_is_refused(make_app):
    app = make_app(FakeLLM(), approver_token=TOKEN)
    assert http(app, "GET", "/approvals", token="wrong")[0] == 403 and http(app, "GET", "/approvals")[0] == 403


def test_a_large_refund_waits_until_a_human_approves_it_over_http(make_app):
    from app.data import OrderStore

    s = OrderStore()
    app = make_app(refund_llm(40.0), store=s, approver_token=TOKEN)
    _, body = chat(app, key="k-40")
    rid = pending_id(app)
    assert rid in body["reply"] and s.refunded == {} and http(app, "GET", "/approvals", token=TOKEN)[1]["pending"][0]["request_id"] == rid
    status, out = http(app, "POST", "/approvals/" + rid, {"approved": True, "approver": "Dana Whitfield"}, token=TOKEN)
    assert status == 200 and out["status"] == "executed" and s.refunded["ORD-10001"] == 40.0
    assert http(app, "GET", "/approvals", token=TOKEN)[1]["pending"] == []


def test_denial_over_http_moves_no_money(make_app):
    from app.data import OrderStore

    s = OrderStore()
    app = make_app(refund_llm(40.0), store=s, approver_token=TOKEN)
    chat(app, key="k-40")
    rid = pending_id(app)
    assert http(app, "POST", "/approvals/" + rid, {"approved": False, "approver": "Dana Whitfield"}, token=TOKEN)[1]["status"] == "denied"
    assert s.refunded == {}


def test_approval_input_is_validated_and_unknown_ids_are_404(make_app):
    app = make_app(refund_llm(40.0), approver_token=TOKEN)
    chat(app, key="k-40")
    rid = pending_id(app)
    assert http(app, "POST", "/approvals/" + rid, {"approved": "yes", "approver": "Dana"}, token=TOKEN)[0] == 422
    assert http(app, "POST", "/approvals/" + rid, {"approved": True, "approver": "auto:low_value_rule"}, token=TOKEN)[0] == 422
    assert http(app, "POST", "/approvals/" + rid, {"approved": True}, token=TOKEN)[0] == 422
    assert http(app, "POST", "/approvals/req-nope", {"approved": True, "approver": "Dana"}, token=TOKEN)[0] == 404


# ---- forget -------------------------------------------------------------------------------
def test_forgetting_a_customer_needs_the_token_and_erases_their_memory(make_app):
    app = make_app(refund_llm(3.0))
    app.settings.approver_token = TOKEN
    chat(app, key="k-3")
    assert app.memory.count("C-100") == 1
    assert http(app, "DELETE", "/customers/C-100/memory")[0] == 403 and app.memory.count("C-100") == 1
    status, out = http(app, "DELETE", "/customers/C-100/memory", token=TOKEN)
    assert status == 200 and out["forgotten"] == 1 and app.memory.count("C-100") == 0


def test_unknown_routes_are_404(make_app):
    app = make_app(FakeLLM(), approver_token=TOKEN)
    assert http(app, "GET", "/nope", token=TOKEN)[0] == 404


# ---- D35: the caller-supplied idempotency key (header Idempotency-Key on POST /chat) -----------------
def test_a_refund_without_a_key_is_rejected_before_anything_runs(make_app):
    from app.data import OrderStore

    s = OrderStore()
    app = make_app(refund_llm(3.0), store=s)
    status, body = chat(app)
    assert status == 400 and "Idempotency-Key" in body["error"] and body["trace_id"]
    assert s.refunded == {} and app.gate.pending() == [] and app.gate.audit == []


def test_a_read_needs_no_key(make_app):
    app = make_app(FakeLLM(route=route("order_status"), plan=plan(("order_agent", {"action": "list"})), synthesize="ok"))
    assert chat(app)[0] == 200


def test_the_same_key_and_the_same_request_moves_money_once(make_app):
    from app.data import OrderStore

    s = OrderStore()
    llm = refund_llm(3.0)
    llm.scripts["synthesize"] = [lambda prompt: prompt]  # show the worker answers, so the duplicate is visible
    app = make_app(llm, store=s)
    first, second = chat(app, key="k-1"), chat(app, key="k-1")
    assert first[0] == second[0] == 200 and s.refunded == {"ORD-10001": 3.0}
    assert "is done" in first[1]["reply"] and "already handled" in second[1]["reply"]
    assert [e["event"] for e in app.gate.audit] == ["executed"]


def test_the_same_amount_spelled_two_ways_under_one_key_is_a_duplicate_not_a_conflict(make_app):
    from app.data import OrderStore

    s = OrderStore()
    app = make_app(refund_llm(2), store=s)
    assert chat(app, key="k-2")[0] == 200
    app.planner.llm.scripts["route"] = [route("refund_request")]
    app.planner.llm.scripts["plan"] = [plan(("order_agent", {"action": "refund", "order_id": "ORD-10001",
                                                              "amount": 2.0, "reason": "scratched"}))]
    status, _ = chat(app, key="k-2")
    assert status == 200 and s.refunded == {"ORD-10001": 2.0}


def test_the_same_key_with_a_different_amount_is_a_409_and_moves_nothing(make_app):
    from app.data import OrderStore

    s = OrderStore()
    app = make_app(refund_llm(3.0), store=s)
    assert chat(app, key="k-3")[0] == 200
    app.planner.llm.scripts["route"] = [route("refund_request")]
    app.planner.llm.scripts["plan"] = [plan(("order_agent", {"action": "refund", "order_id": "ORD-10001",
                                                              "amount": 4.0, "reason": "scratched"}))]
    status, body = chat(app, key="k-3")
    assert status == 409 and "different request" in body["error"]
    assert s.refunded == {"ORD-10001": 3.0}


def test_two_customers_can_send_the_same_key_without_meeting(make_app):
    from app.data import OrderStore

    s = OrderStore()
    p = plan(("order_agent", {"action": "refund", "order_id": "ORD-10004", "amount": 3.0, "reason": "x"}))
    app = make_app(FakeLLM(route=route("refund_request"), plan=p, synthesize="ok"), store=s)
    assert chat(app, "C-200", key="shared")[0] == 200
    assert s.refunded == {"ORD-10004": 3.0}
    other = refund_llm(3.0)
    app2 = make_app(other, store=s)
    assert chat(app2, "C-100", key="shared")[0] == 200 and s.refunded == {"ORD-10004": 3.0, "ORD-10001": 3.0}


@pytest.mark.parametrize("key", ["", "has space", "x" * 129, "caf\u00e9"])
def test_a_malformed_key_is_a_422_and_the_model_is_never_called(make_app, key):
    llm = FakeLLM()
    status, _ = chat(make_app(llm), key=key)
    assert status == 422 and llm.calls == []
