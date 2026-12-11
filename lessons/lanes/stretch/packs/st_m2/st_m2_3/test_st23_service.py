"""ST-2.3 service tests: the hosted specialist's HTTP-shaped interface, in-process. Offline."""
import json
import os

import pytest

from agent_service import (AgentService, InProcessTransport, MAX_BODY_BYTES, RESULT_KEYS, handle_request)
from fakes import SpecialistWorker

TOKEN = "t0ken"
H = {"X-Agent-Token": TOKEN}


def call(svc, method, path, body=None, headers=H):
    raw = b"" if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    return handle_request(svc, method, path, raw, headers)


def task(task_id="t1", **kw):
    return dict({"task_id": task_id, "customer_id": "C-100", "task": {"question": "refund window?"}}, **kw)


@pytest.fixture
def svc():
    return AgentService(SpecialistWorker(), token=TOKEN)


def test_health_needs_no_token(svc):
    assert call(svc, "GET", "/health", headers={}) == (200, {"status": "ok"})


def test_descriptor_names_the_agent_and_the_endpoints(svc):
    status, d = call(svc, "GET", "/descriptor")
    assert status == 200 and d["name"] == "policy_agent" and "POST /tasks" in d["endpoints"].values()


@pytest.mark.parametrize("headers", [{}, {"X-Agent-Token": "wrong"}, {"x-agent-token": ""}])
def test_every_route_but_health_rejects_a_missing_or_wrong_token(svc, headers):
    for method, path in (("GET", "/descriptor"), ("POST", "/tasks")):
        assert call(svc, method, path, task(), headers)[0] == 403
    assert svc.worker.runs == []


def test_an_unset_server_token_fails_closed():
    open_svc = AgentService(SpecialistWorker(), token="")
    assert call(open_svc, "POST", "/tasks", task(), {"X-Agent-Token": ""})[0] == 403
    assert call(open_svc, "POST", "/tasks", task(), {})[0] == 403


def test_a_good_task_runs_the_worker_with_the_callers_customer(svc):
    status, out = call(svc, "POST", "/tasks", task())
    assert status == 200 and out["task_id"] == "t1"
    assert set(out["result"]) == RESULT_KEYS and out["result"]["ok"] is True
    assert svc.worker.runs[0][1]["customer_id"] == "C-100"


@pytest.mark.parametrize("body", [
    {"customer_id": "C-1", "task": {}},                       # no task_id
    {"task_id": "", "customer_id": "C-1", "task": {}},        # blank id
    {"task_id": "a", "customer_id": "C-1", "task": "text"},   # task not an object
    {"task_id": "a", "task": {}},                             # no customer
    [1, 2, 3],
])
def test_malformed_requests_are_422_and_never_reach_the_worker(svc, body):
    status, out = call(svc, "POST", "/tasks", body)
    assert status == 422 and out["error"]["type"] == "bad_request"
    assert svc.worker.runs == []


def test_bad_json_is_400_and_oversize_is_413(svc):
    assert call(svc, "POST", "/tasks", b"{not json")[0] == 400
    assert call(svc, "POST", "/tasks", b"x" * (MAX_BODY_BYTES + 1))[0] == 413


def test_unknown_path_is_404_and_wrong_method_is_405(svc):
    assert call(svc, "GET", "/nope")[0] == 404
    assert call(svc, "GET", "/tasks")[0] == 405
    assert call(svc, "POST", "/health")[0] == 405


def test_a_crashing_worker_is_500_and_the_error_text_does_not_leak():
    svc = AgentService(SpecialistWorker("raise"), token=TOKEN)
    status, out = call(svc, "POST", "/tasks", task())
    assert status == 500 and "password" not in json.dumps(out)


@pytest.mark.parametrize("mode", ["malformed", "bad_confidence"])
def test_a_malformed_worker_result_is_502(mode):
    svc = AgentService(SpecialistWorker(mode), token=TOKEN)
    assert call(svc, "POST", "/tasks", task())[0] == 502


def test_the_same_task_id_runs_once_and_returns_the_same_result(svc):
    first = call(svc, "POST", "/tasks", task("same"))[1]
    second = call(svc, "POST", "/tasks", task("same"))[1]
    assert len(svc.worker.runs) == 1
    assert second["duplicate"] is True and second["result"] == first["result"]


def test_at_capacity_the_service_says_503_without_running_the_worker():
    svc = AgentService(SpecialistWorker(), token=TOKEN, max_in_flight=2)
    svc.in_flight = 2
    assert call(svc, "POST", "/tasks", task())[0] == 503 and svc.worker.runs == []


def test_in_process_transport_round_trips_json(svc):
    status, raw = InProcessTransport(svc).request("POST", "/tasks", task(), H)
    assert status == 200 and json.loads(raw.decode())["result"]["agent"] == "policy_agent"


@pytest.mark.skipif(os.environ.get("ST_LOOPBACK") != "1", reason="set ST_LOOPBACK=1 to bind a loopback port")
def test_the_same_service_over_real_loopback_http(svc):
    import threading
    from agent_service import HttpTransport, serve
    server = serve(svc, "127.0.0.1", 0)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        tr = HttpTransport("http://127.0.0.1:%d" % server.server_address[1])
        assert tr.request("GET", "/health", timeout=2)[0] == 200
        status, raw = tr.request("POST", "/tasks", task("lo"), H, timeout=2)
        assert status == 200 and json.loads(raw)["task_id"] == "lo"
        assert tr.request("POST", "/tasks", task("lo2"), {"X-Agent-Token": "bad"}, timeout=2)[0] == 403
    finally:
        server.shutdown()
        server.server_close()


# ---- review fixes (R-lanesb-05..11) ----------------------------------------------------------------
import threading  # noqa: E402


def test_deeply_nested_json_is_400_not_a_crash(svc):
    assert call(svc, "POST", "/tasks", b"[" * 10000)[0] == 400


def test_same_task_id_with_a_different_customer_or_task_is_a_conflict_and_runs_nothing_more(svc):
    first = call(svc, "POST", "/tasks", task("same"))
    other_customer = call(svc, "POST", "/tasks", task("same", customer_id="C-200"))
    other_task = call(svc, "POST", "/tasks", task("same", task={"question": "something else"}))
    assert first[0] == 200
    assert other_customer[0] == 409 and other_customer[1]["error"]["type"] == "task_id_reused"
    assert other_task[0] == 409
    assert len(svc.worker.runs) == 1
    assert "refund window" not in json.dumps(other_customer[1])  # never the first caller's result


def test_the_done_cache_is_bounded():
    svc = AgentService(SpecialistWorker(), token=TOKEN, max_done=5)
    for i in range(20):
        call(svc, "POST", "/tasks", task("t%d" % i))
    assert len(svc.done) == 5


def test_a_failed_outcome_is_cached_by_id_so_a_retry_does_not_run_the_worker_again():
    svc = AgentService(SpecialistWorker("malformed"), token=TOKEN)
    first = call(svc, "POST", "/tasks", task("m"))
    again = call(svc, "POST", "/tasks", task("m"))
    assert first[0] == again[0] == 502 and len(svc.worker.runs) == 1


def test_a_result_that_cannot_be_serialised_is_502_and_is_not_cached_as_a_success():
    class SetWorker(SpecialistWorker):
        def run(self, task, ctx):
            res = super().run(task, ctx)
            res["data"] = {"s": {1, 2}}
            return res

    svc = AgentService(SetWorker(), token=TOKEN)
    status, out = call(svc, "POST", "/tasks", task("s"))
    assert status == 502 and "result" not in out
    assert InProcessTransport(svc).request("POST", "/tasks", task("s2"), H)[0] == 502  # no exception either


def test_a_duplicate_that_arrives_while_the_first_is_running_does_not_run_twice():
    started, release = threading.Event(), threading.Event()

    class Slow(SpecialistWorker):
        def run(self, task, ctx):
            started.set()
            release.wait(2)
            return super().run(task, ctx)

    svc = AgentService(Slow(), token=TOKEN)
    results = []
    t = threading.Thread(target=lambda: results.append(call(svc, "POST", "/tasks", task("slow"))))
    t.start()
    assert started.wait(2)
    second = call(svc, "POST", "/tasks", task("slow"))
    release.set()
    t.join(2)
    assert second[0] == 503 and second[1]["error"]["type"] == "busy"
    assert results[0][0] == 200 and len(svc.worker.runs) == 1


def test_concurrent_in_flight_never_exceeds_the_limit():
    gate = threading.Event()
    peak = {"n": 0, "now": 0}
    lock = threading.Lock()

    class Counting(SpecialistWorker):
        def run(self, task, ctx):
            with lock:
                peak["now"] += 1
                peak["n"] = max(peak["n"], peak["now"])
            gate.wait(0.05)
            with lock:
                peak["now"] -= 1
            return super().run(task, ctx)

    svc = AgentService(Counting(), token=TOKEN, max_in_flight=2)
    ts = [threading.Thread(target=call, args=(svc, "POST", "/tasks", task("c%d" % i))) for i in range(12)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(3)
    assert peak["n"] <= 2 and svc.in_flight == 0


def test_the_service_logs_id_status_and_duration_but_not_the_body(svc, caplog):
    import logging
    with caplog.at_level(logging.INFO, logger="agent_service"):
        call(svc, "POST", "/tasks", task("logged"))
    line = " ".join(r.getMessage() for r in caplog.records)
    assert "task_id=logged" in line and "status=200" in line and "duration_ms=" in line
    assert "refund window" not in line and TOKEN not in line


def test_http_transport_refuses_plain_http_to_a_non_loopback_host():
    from agent_service import HttpTransport
    with pytest.raises(ValueError):
        HttpTransport("http://example.test")
    HttpTransport("https://example.test")
    HttpTransport("http://127.0.0.1:9")


@pytest.mark.skipif(os.environ.get("ST_LOOPBACK") != "1", reason="set ST_LOOPBACK=1 to bind a loopback port")
def test_a_stalled_or_lying_client_cannot_block_the_service(svc):
    import socket
    import time
    from agent_service import HttpTransport, serve
    server = serve(svc, "127.0.0.1", 0, socket_timeout_s=1.0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    tr = HttpTransport("http://127.0.0.1:%d" % port)
    socks = []
    try:
        s1 = socket.create_connection(("127.0.0.1", port))
        s1.sendall(b"POST /tasks HTTP/1.1\r\nHost: x\r\nContent-Length: 100\r\n\r\nx")  # promises 100, sends 1
        socks.append(s1)
        t0 = time.monotonic()
        assert tr.request("GET", "/health", timeout=2)[0] == 200
        assert time.monotonic() - t0 < 2
        s2 = socket.create_connection(("127.0.0.1", port))
        s2.sendall(b"POST /tasks HTTP/1.1\r\nHost: x\r\nContent-Length: -1\r\n\r\n")
        socks.append(s2)
        assert b" 400 " in s2.recv(4096).split(b"\r\n")[0]
        s3 = socket.create_connection(("127.0.0.1", port))
        s3.sendall(b"POST /tasks HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\n\r\n")
        socks.append(s3)
        assert b" 400 " in s3.recv(4096).split(b"\r\n")[0]
        s4 = socket.create_connection(("127.0.0.1", port))
        s4.sendall(b"POST /tasks HTTP/1.1\r\nHost: x\r\nContent-Length: 999999\r\n\r\n")
        socks.append(s4)
        assert b" 413 " in s4.recv(4096).split(b"\r\n")[0]
    finally:
        for s in socks:
            s.close()
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(os.environ.get("ST_LOOPBACK") != "1", reason="set ST_LOOPBACK=1 to bind a loopback port")
def test_a_server_that_hangs_up_gives_an_unreachable_result_not_an_exception():
    import socket
    from agent_service import HttpTransport, RemoteAgent
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(5)

    def hang_up():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            c.recv(4096)
            c.close()

    threading.Thread(target=hang_up, daemon=True).start()
    try:
        agent = RemoteAgent("policy_agent", HttpTransport("http://127.0.0.1:%d" % srv.getsockname()[1]), "t",
                            max_attempts=1, timeout_s=2)
        res = agent.run({"question": "q"}, {"customer_id": "C"})
        assert not res["ok"] and res["data"]["error"] == "unreachable"
    finally:
        srv.close()


# --- round 2 ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", ["x\nINFO agent_service: task_id=ADMIN", "a b", "x\r", "a" * 129, "é"])
def test_a_task_id_that_could_forge_a_log_line_is_a_422_and_nothing_is_logged(svc, caplog, bad):
    import logging
    with caplog.at_level(logging.INFO, logger="agent_service"):
        status, out = call(svc, "POST", "/tasks", task(bad))
    assert status == 422 and out["error"]["type"] == "bad_request"
    assert not any("\n" in r.getMessage() or "ADMIN" in r.getMessage() for r in caplog.records)


def test_ordinary_task_ids_still_pass(svc):
    assert call(svc, "POST", "/tasks", task("order-17_retry.2:a"))[0] == 200


def test_the_http_transport_ignores_proxy_environment_variables(monkeypatch):
    import urllib.request
    from agent_service import HttpTransport
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    # the default opener would pick the proxy up, and the token header would go to it
    assert any(getattr(h, "proxies", None) for h in urllib.request.build_opener().handlers)
    handlers = HttpTransport._opener().handlers
    assert not any(getattr(h, "proxies", None) for h in handlers)
