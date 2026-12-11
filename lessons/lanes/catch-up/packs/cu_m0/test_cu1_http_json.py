# Acceptance tests for CU-0.1 micro-exercise: classify_response. Offline, no network.
import json

import pytest
from http_json import classify_response


def api_error(kind, message="x", request_id="req_1", details=None):
    err = {"type": kind, "message": message}
    if details:
        err["details"] = details
    return json.dumps({"type": "error", "error": err, "request_id": request_id})


def test_good_response_is_ok():
    r = classify_response(200, '{"type": "message", "stop_reason": "end_turn"}')
    assert r["ok"] is True and r["kind"] == "ok" and r["retryable"] is False


def test_200_with_invalid_json_is_bad_json_and_says_where():
    r = classify_response(200, '{"type": "message", ')
    assert r["ok"] is False and r["kind"] == "bad_json"
    assert "line 1" in r["message"]


def test_200_with_json_that_is_not_an_object_is_bad_json():
    assert classify_response(200, "[1, 2]")["kind"] == "bad_json"


def test_200_with_empty_body_is_bad_json():
    assert classify_response(200, "")["kind"] == "bad_json"


def test_400_reads_error_type_message_and_request_id():
    r = classify_response(400, api_error("invalid_request_error", "max_tokens is required", "req_42"))
    assert (r["ok"], r["kind"], r["message"], r["request_id"]) == (
        False, "invalid_request_error", "max_tokens is required", "req_42")
    assert r["retryable"] is False


@pytest.mark.parametrize("status,kind", [(401, "authentication_error"), (403, "permission_error"),
                                         (404, "not_found_error"), (413, "request_too_large")])
def test_client_errors_are_not_retryable(status, kind):
    r = classify_response(status, api_error(kind))
    assert r["kind"] == kind and r["retryable"] is False


@pytest.mark.parametrize("status,kind", [(429, "rate_limit_error"), (500, "api_error"),
                                         (529, "overloaded_error"), (504, "timeout_error")])
def test_transient_errors_are_retryable(status, kind):
    assert classify_response(status, api_error(kind))["retryable"] is True


def test_spend_cap_429_is_not_retryable():
    body = api_error("rate_limit_error", "limit", details={"error_code": "enforced_spend_limit_reached"})
    r = classify_response(429, body)
    assert r["kind"] == "rate_limit_error" and r["retryable"] is False


def test_html_error_page_from_a_proxy_is_still_reported():
    r = classify_response(502, "<html><body>Bad gateway</body></html>")
    assert r["kind"] == "http_502" and "Bad gateway" in r["message"] and r["retryable"] is True


def test_html_message_is_cut_to_80_characters():
    assert len(classify_response(503, "x" * 500)["message"]) == 80


def test_error_body_that_is_json_but_not_an_api_error():
    r = classify_response(400, '{"detail": "nope"}')
    assert r["kind"] == "http_400" and r["ok"] is False


def test_2xx_range_edges():
    assert classify_response(204, "{}")["ok"] is True
    assert classify_response(300, "{}")["ok"] is False


def test_status_must_be_an_int():
    with pytest.raises(TypeError):
        classify_response("200", "{}")
