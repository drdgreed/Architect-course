# Acceptance tests for ST-PP3.1: a worker as a separate A2A-style service with an in-process transport.
# Reads a2a_worker.py from LAB_DIR; uses the provided worker_fakes.py. No sockets, no network.
import json

import pytest

import a2a_worker as aw
import worker_fakes as wf

TOKEN = "test-token-not-a-secret"


def build(clock=None, **kw):
    clock = clock or wf.SimClock()
    handler = wf.KnowledgeHandler()
    service = aw.WorkerService(aw.AgentCard("knowledge", "1.0", ["kb_search", "kb_faq"]), handler, TOKEN, clock=clock.now)
    transport = aw.InProcessTransport(service)
    return clock, handler, service, transport


def remote(transport, clock, **kw):
    return aw.RemoteWorker(transport, TOKEN, sleep=clock.sleep, clock=clock.now, **kw)


def raw(**kw):
    m = {"method": "tasks/send", "task_id": "t1", "skill": "kb_search", "input": {"query": "refund"}, "trace_id": "tr-1", "token": TOKEN}
    m.update(kw)
    return json.dumps(m).encode()


def ask(service, **kw):
    return json.loads(service.handle_bytes(raw(**kw)).decode())


# --- discovery and the happy path ------------------------------------------------------------------

def test_the_card_lists_name_version_and_skills():
    clock, _, _, transport = build()
    card = remote(transport, clock).card()
    assert card["name"] == "knowledge" and card["version"] == "1.0" and sorted(card["skills"]) == ["kb_faq", "kb_search"]
    assert "token" not in json.dumps(card)


def test_a_task_completes_and_the_trace_id_comes_back():
    _, _, service, _ = build()
    r = ask(service)
    assert r["state"] == "completed" and r["task_id"] == "t1" and r["trace_id"] == "tr-1"
    assert r["output"]["hits"] == ["kb-003"] and r["output"]["trace_id"] == "tr-1"


def test_the_remote_proxy_returns_what_a_local_call_returns():
    clock, handler, _, transport = build()
    local = wf.KnowledgeHandler()
    out = remote(transport, clock).call("kb_search", {"query": "shipping days"}, "tr-9")
    assert out == local("kb_search", {"query": "shipping days"}, "tr-9")


def test_the_wire_carries_bytes_and_a_non_json_input_fails_before_the_service_runs():
    clock, handler, _, transport = build()
    with pytest.raises(TypeError):
        transport.send("not bytes")
    with pytest.raises(TypeError):
        remote(transport, clock).call("kb_search", {"query": object()}, "tr-1")
    assert handler.calls == 0


# --- rejections: the service does not trust the caller ---------------------------------------------

@pytest.mark.parametrize("token", ["wrong", "", None])
def test_a_bad_or_missing_token_is_rejected_and_the_handler_never_runs(token):
    _, handler, service, _ = build()
    r = ask(service, token=token)
    assert r["state"] == "rejected" and r["error"]["code"] == "unauthorized" and handler.calls == 0


def test_a_skill_not_on_the_card_is_rejected():
    _, handler, service, _ = build()
    r = ask(service, skill="issue_refund")
    assert r["state"] == "rejected" and r["error"]["code"] == "unknown_skill" and handler.calls == 0


@pytest.mark.parametrize("bad", [b"{not json", b"[]", b"\xff\xfe", json.dumps({"method": "tasks/send"}).encode()])
def test_malformed_requests_are_rejected_not_raised(bad):
    _, handler, service, _ = build()
    r = json.loads(service.handle_bytes(bad).decode())
    assert r["state"] == "rejected" and r["error"]["code"] == "bad_request" and handler.calls == 0


def test_an_oversized_request_is_rejected():
    _, handler, service, _ = build()
    r = json.loads(service.handle_bytes(raw(input={"query": "x" * 70000})).decode())
    assert r["error"]["code"] == "too_large" and handler.calls == 0


def test_invalid_input_is_a_non_retryable_failure_with_a_clear_code():
    _, _, service, _ = build()
    r = ask(service, input={"query": ""})
    assert r["state"] == "failed" and r["error"]["code"] == "invalid_input" and r["error"]["retryable"] is False


def test_an_unexpected_exception_does_not_leak_its_message():
    _, handler, service, _ = build()
    r = ask(service, skill="kb_faq")           # fine
    assert r["state"] == "completed"

    def explode(skill, payload, trace_id):
        raise RuntimeError("db password is hunter2")

    service.handler = explode
    r = ask(service, task_id="t2")
    assert r["state"] == "failed" and r["error"]["code"] == "internal" and "hunter2" not in json.dumps(r)


def test_a_transient_failure_is_marked_retryable():
    _, handler, service, _ = build()
    handler.fail_next = 1
    r = ask(service)
    assert r["state"] == "failed" and r["error"]["code"] == "unavailable" and r["error"]["retryable"] is True


def test_an_expired_deadline_fails_without_running_the_handler():
    clock, handler, service, _ = build()
    r = ask(service, deadline_ts=clock.now() - 1)
    assert r["error"]["code"] == "deadline_exceeded" and handler.calls == 0
    assert ask(service, task_id="t2", deadline_ts=clock.now() + 5)["state"] == "completed"


# --- idempotency -----------------------------------------------------------------------------------

def test_the_same_task_id_and_content_runs_the_handler_once():
    _, handler, service, _ = build()
    a, b = ask(service), ask(service)
    assert a == b and handler.calls == 1


def test_the_same_task_id_with_different_content_is_a_conflict():
    _, handler, service, _ = build()
    ask(service)
    r = ask(service, input={"query": "shipping"})
    assert r["state"] == "rejected" and r["error"]["code"] == "conflict" and handler.calls == 1


def test_a_failed_task_can_be_retried_under_the_same_task_id():
    _, handler, service, _ = build()
    handler.fail_next = 1
    assert ask(service)["state"] == "failed"
    assert ask(service)["state"] == "completed" and handler.calls == 2


# --- the client: retries, lost replies, breaker ---------------------------------------------------

def test_a_dropped_request_is_retried_with_backoff_and_succeeds():
    clock, handler, _, transport = build()
    flaky = wf.FlakyTransport(transport, fail_first=2)
    out = remote(flaky, clock, base=0.5).call("kb_search", {"query": "refund"}, "tr-1")
    assert out["hits"] == ["kb-003"] and flaky.sent == 3 and clock.sleeps == [0.5, 1.0]


def test_a_lost_reply_is_retried_and_the_handler_still_runs_once():
    clock, handler, _, transport = build()
    flaky = wf.FlakyTransport(transport, drop_response_first=1)
    out = remote(flaky, clock).call("kb_search", {"query": "refund"}, "tr-1")
    assert out["hits"] == ["kb-003"] and handler.calls == 1 and flaky.sent == 2


def test_a_retryable_failure_from_the_worker_is_retried():
    clock, handler, _, transport = build()
    handler.fail_next = 2
    assert remote(transport, clock).call("kb_faq", {}, "tr-1")["answer"]
    assert handler.calls == 3


def test_a_non_retryable_failure_is_raised_at_once_with_its_code():
    clock, handler, _, transport = build()
    with pytest.raises(aw.WorkerError) as e:
        remote(transport, clock).call("kb_search", {"query": ""}, "tr-1")
    assert e.value.code == "invalid_input" and e.value.retryable is False and handler.calls == 1 and clock.sleeps == []


def test_rejection_by_the_service_surfaces_as_a_worker_error():
    clock, _, _, transport = build()
    bad = aw.RemoteWorker(transport, "wrong-token", sleep=clock.sleep, clock=clock.now)
    with pytest.raises(aw.WorkerError) as e:
        bad.call("kb_search", {"query": "refund"}, "tr-1")
    assert e.value.code == "unauthorized"


def test_attempts_run_out_with_an_unavailable_error():
    clock, _, _, transport = build()
    flaky = wf.FlakyTransport(transport, fail_first=99)
    with pytest.raises(aw.WorkerUnavailable):
        remote(flaky, clock, attempts=3).call("kb_search", {"query": "refund"}, "tr-1")
    assert flaky.sent == 3


def test_the_breaker_opens_after_consecutive_failed_calls_then_probes_after_the_reset():
    clock, _, _, transport = build()
    flaky = wf.FlakyTransport(transport, fail_first=99)
    w = remote(flaky, clock, attempts=1, breaker_threshold=2, reset_after=30.0)
    for _ in range(2):
        with pytest.raises(aw.WorkerUnavailable):
            w.call("kb_search", {"query": "refund"}, "tr-1")
    assert w.state == "open"
    sent = flaky.sent
    with pytest.raises(aw.CircuitOpen):
        w.call("kb_search", {"query": "refund"}, "tr-1")
    assert flaky.sent == sent                              # an open breaker sends nothing
    clock.advance(31)
    assert w.state == "half_open"
    flaky.fail_first = 0
    assert w.call("kb_search", {"query": "refund"}, "tr-1")["hits"]
    assert w.state == "closed"


def test_a_failed_probe_reopens_the_breaker():
    clock, _, _, transport = build()
    flaky = wf.FlakyTransport(transport, fail_first=99)
    w = remote(flaky, clock, attempts=1, breaker_threshold=1, reset_after=30.0)
    with pytest.raises(aw.WorkerUnavailable):
        w.call("kb_faq", {}, "t")
    clock.advance(31)
    with pytest.raises(aw.WorkerUnavailable):
        w.call("kb_faq", {}, "t")
    assert w.state == "open"


def test_each_call_gets_its_own_task_id_unless_the_caller_supplies_one():
    clock, handler, _, transport = build()
    w = remote(transport, clock)
    w.call("kb_search", {"query": "refund"}, "tr-1")
    w.call("kb_search", {"query": "refund"}, "tr-2")
    assert handler.calls == 2
    w.call("kb_search", {"query": "refund"}, "tr-3", task_id="fixed")
    w.call("kb_search", {"query": "refund"}, "tr-3", task_id="fixed")
    assert handler.calls == 3


def test_the_deadline_is_fixed_for_the_whole_call_across_retries():
    clock, handler, _, transport = build()
    flaky = wf.FlakyTransport(transport, fail_first=3)
    w = remote(flaky, clock, attempts=4, base=20.0, timeout_s=10.0)     # backoff 20+40+80 s outruns a 10 s budget
    with pytest.raises(aw.WorkerError) as e:
        w.call("kb_search", {"query": "refund"}, "tr-1")
    assert e.value.code == "deadline_exceeded" and handler.calls == 0


# ---- review fixes (R-lanesb-06, 36..40) ---------------------------------------------------------------
import threading  # noqa: E402


def test_two_clients_and_a_restarted_client_never_share_task_ids():
    clock, handler, _, transport = build()
    a, b = remote(transport, clock), remote(transport, clock)       # two clients, each with a fresh counter
    out_a = a.call("kb_search", {"query": "refund"}, "tr-a")
    out_b = b.call("kb_search", {"query": "shipping"}, "tr-b")       # was: WorkerError conflict
    assert out_a["trace_id"] == "tr-a" and out_b["trace_id"] == "tr-b" and handler.calls == 2
    same = remote(transport, clock).call("kb_search", {"query": "refund"}, "tr-c")   # same payload, new client
    assert same["trace_id"] == "tr-c" and handler.calls == 3         # was: A's cached result, handler skipped


def test_generated_task_ids_are_unique_and_keep_the_prefix_as_a_tag():
    clock, _, _, transport = build()
    ids = []

    class Spy(object):
        def send(self, raw_bytes):
            ids.append(json.loads(raw_bytes.decode()).get("task_id"))
            return transport.send(raw_bytes)

    w = remote(Spy(), clock, prefix="kb")
    for i in range(3):
        w.call("kb_faq", {}, "t%d" % i)
    assert len(set(ids)) == 3 and all(i.startswith("kb-") for i in ids)


@pytest.mark.parametrize("token", ["", None, 5])
def test_a_service_cannot_be_built_without_a_real_token(token):
    with pytest.raises(ValueError):
        aw.WorkerService(aw.AgentCard("k", "1", ["kb_faq"]), wf.KnowledgeHandler(), token)


def test_a_request_with_no_token_field_is_rejected_by_a_service_with_a_token():
    _, handler, service, _ = build()
    msg = json.loads(raw().decode())
    del msg["token"]
    r = json.loads(service.handle_bytes(json.dumps(msg).encode()).decode())
    assert r["error"]["code"] == "unauthorized" and handler.calls == 0
    for bad in (None, 0, ["x"], {"t": 1}):
        assert ask(service, token=bad)["error"]["code"] == "unauthorized"


def test_deeply_nested_json_is_a_bad_request_not_a_crash():
    _, handler, service, _ = build()
    r = json.loads(service.handle_bytes(b"[" * 10000).decode())
    assert r["state"] == "rejected" and r["error"]["code"] == "bad_request" and handler.calls == 0


class _Replying(object):
    def __init__(self, reply):
        self.reply = reply

    def send(self, raw_bytes):
        return self.reply if isinstance(self.reply, bytes) else self.reply(raw_bytes)


@pytest.mark.parametrize("reply", [
    b"<html>bad gateway</html>",
    b"[]",
    b'{"task_id": "x"}',
    json.dumps({"task_id": "someone-else", "state": "completed", "output": {"hits": ["kb-999"]}}).encode(),
    json.dumps({"task_id": "ignored", "state": "weird"}).encode(),
])
def test_a_garbled_or_misdirected_reply_is_unavailable_not_trusted_and_not_a_crash(reply):
    clock, _, _, _ = build()
    w = remote(_Replying(reply), clock, attempts=2)
    with pytest.raises(aw.WorkerUnavailable) as e:
        w.call("kb_search", {"query": "refund"}, "tr-1")
    assert e.value.code == "bad_response"


def test_a_reply_for_another_task_is_never_returned_as_the_answer():
    clock, _, _, _ = build()

    def other(raw_bytes):
        return json.dumps({"task_id": "other-task", "state": "completed", "output": {"hits": ["kb-999"]}}).encode()

    with pytest.raises(aw.WorkerUnavailable):
        remote(_Replying(other), clock, attempts=1).call("kb_search", {"query": "x"}, "tr-1")


@pytest.mark.parametrize("n", [0, -1, 1.5, True, None])
def test_attempts_must_be_a_positive_int(n):
    clock, _, _, transport = build()
    with pytest.raises(ValueError):
        remote(transport, clock, attempts=n)


def test_a_healthy_non_retryable_answer_ends_the_failure_streak():
    clock, _, _, transport = build()
    flaky = wf.FlakyTransport(transport, fail_first=1)
    w = remote(flaky, clock, attempts=1, breaker_threshold=2)
    with pytest.raises(aw.WorkerUnavailable):
        w.call("kb_search", {"query": "refund"}, "tr-1")            # failure 1
    with pytest.raises(aw.WorkerError):
        w.call("kb_search", {"query": ""}, "tr-2")                   # the worker answered: not a health failure
    flaky.fail_first = 1
    with pytest.raises(aw.WorkerUnavailable):
        w.call("kb_search", {"query": "refund"}, "tr-3")            # failure 1 again, not 2
    assert w.state == "closed"


def test_a_healthy_non_retryable_answer_closes_a_half_open_breaker():
    clock, _, _, transport = build()
    flaky = wf.FlakyTransport(transport, fail_first=1)
    w = remote(flaky, clock, attempts=1, breaker_threshold=1, reset_after=30.0)
    with pytest.raises(aw.WorkerUnavailable):
        w.call("kb_faq", {}, "t")
    clock.advance(31)
    assert w.state == "half_open"
    with pytest.raises(aw.WorkerError):
        w.call("kb_search", {"query": ""}, "t")
    assert w.state == "closed"


def test_a_value_error_from_a_bug_in_the_handler_is_internal_and_does_not_leak():
    _, _, service, _ = build()

    def buggy(skill, payload, trace_id):
        return int("secret-token-123")      # ValueError, but a bug, not the caller's mistake

    service.handler = buggy
    r = ask(service)
    assert r["error"]["code"] == "internal" and r["error"]["retryable"] is False
    assert "secret-token-123" not in json.dumps(r)


def test_only_the_marked_invalid_input_error_is_the_callers_fault():
    _, _, service, _ = build()

    def raises(skill, payload, trace_id):
        raise aw.InvalidInput("query is required")

    service.handler = raises
    r = ask(service)
    assert r["error"]["code"] == "invalid_input" and r["error"]["message"] == "query is required"


def test_a_class_that_merely_has_the_name_transienterror_is_not_retried():
    _, _, service, _ = build()

    class TransientError(Exception):      # same name, no marker
        pass

    def raises(skill, payload, trace_id):
        raise TransientError("x")

    service.handler = raises
    assert ask(service)["error"]["code"] == "internal"


def test_the_done_cache_is_bounded_and_a_duplicate_in_flight_does_not_run_twice():
    _, handler, service, _ = build()
    service.max_done = 3
    for i in range(10):
        ask(service, task_id="t%d" % i)
    assert len(service._done) == 3

    started, release = threading.Event(), threading.Event()

    def slow(skill, payload, trace_id):
        started.set()
        release.wait(2)
        return {"hits": [], "trace_id": trace_id}

    service.handler = slow
    first = []
    t = threading.Thread(target=lambda: first.append(ask(service, task_id="slow")))
    t.start()
    assert started.wait(2)
    dup = ask(service, task_id="slow")
    release.set()
    t.join(2)
    assert dup["error"]["code"] == "in_progress" and dup["error"]["retryable"] is True
    assert first[0]["state"] == "completed"
