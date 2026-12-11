# ST-1.4: the optional live script, tested with a fake transport. Dry run is the default and never spends.
import json

import pack_data
import pytest

pytestmark = pytest.mark.skipif(not pack_data.have_pp1(), reason="PP-1 corpus not found; set PP1_DIR")
live = pytest.importorskip("live_compare")
from test_st14_embeddings import FULL, FakeTransport  # noqa: E402


def test_dry_run_makes_no_call_and_exits_zero_when_the_plan_is_fine(capsys):
    t = FakeTransport()
    assert live.main([], env=FULL, transport=t) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["mode"] == "dry-run" and out["ok"] is True and out["cap_usd"] == 0.25 and t.requests == []


def test_dry_run_with_missing_settings_exits_two(capsys):
    assert live.main([], env={}, transport=FakeTransport()) == 2
    assert "VOYAGE_MODEL is not set" in capsys.readouterr().out


def test_run_needs_both_a_cap_and_explicit_confirmation(tmp_path):
    t = FakeTransport()
    assert live.main(["--run", "--yes-spend"], env=FULL, transport=t, out_dir=str(tmp_path)) == 2
    assert live.main(["--run", "--cap-usd", "0.25"], env=FULL, transport=t, out_dir=str(tmp_path)) == 2
    assert t.requests == [] and list(tmp_path.iterdir()) == []


def test_a_confirmed_run_writes_a_result_file_and_never_prints_the_key(tmp_path, capsys):
    t = FakeTransport(tokens_per_text=10)
    env = dict(FULL, VOYAGE_API_KEY="sk-test-12345")
    assert live.main(["--run", "--yes-spend", "--cap-usd", "0.25"], env=env, transport=t, out_dir=str(tmp_path)) == 0
    result = json.load(open(tmp_path / "st14_embedding_compare.json"))
    assert set(result) >= {"toy", "hosted", "compare", "tokens", "spent_usd", "model"} and result["model"] == "m"
    assert all(r["body"]["input_type"] in ("document", "query") for r in t.requests)
    assert "Bearer" not in capsys.readouterr().out and "sk-test-12345" not in open(tmp_path / "st14_embedding_compare.json").read()


def test_a_cap_below_the_estimate_is_refused_before_any_call(tmp_path):
    t = FakeTransport()
    env = dict(FULL, VOYAGE_PRICE_USD_PER_MTOK="100000")           # an absurd price, so the estimate is far over the cap
    code = live.main(["--run", "--yes-spend", "--cap-usd", "0.01"], env=env, transport=t, out_dir=str(tmp_path))
    assert code == 2 and t.requests == []


def test_a_failing_service_gives_exit_one_and_no_result_file(tmp_path):
    code = live.main(["--run", "--yes-spend", "--cap-usd", "0.25"], env=FULL, transport=FakeTransport(status=500), out_dir=str(tmp_path))
    assert code == 1 and list(tmp_path.iterdir()) == []


# R-LA-17, R-LA-37
@pytest.mark.parametrize("cap", ["nan", "inf", "0", "-1"])
def test_a_cap_flag_that_is_not_a_finite_positive_number_exits_two(cap, tmp_path):
    t = FakeTransport()
    with pytest.raises(SystemExit) as e:
        live.main(["--run", "--yes-spend", "--cap-usd", cap], env=FULL, transport=t, out_dir=str(tmp_path))
    assert e.value.code == 2 and t.requests == []


def test_a_network_failure_is_reported_with_exit_one_not_a_traceback(tmp_path, capsys):
    def broken(method, url, headers, body):
        raise live.EmbeddingError("network call failed: URLError")

    assert live.main(["--run", "--yes-spend", "--cap-usd", "0.25"], env=FULL, transport=broken, out_dir=str(tmp_path)) == 1
    assert "stopped" in capsys.readouterr().err


# R2-lanes-a-13, -26: no redirects, and a base URL with credentials is not printed.
def test_the_transport_refuses_to_follow_a_redirect_with_the_bearer_header():
    import urllib.request
    handler = live._NoRedirect()
    req = urllib.request.Request("https://api.example.test/v1/embeddings", data=b"{}", method="POST",
                                 headers={"Authorization": "Bearer SECRET"})
    for code in (301, 302, 303, 307, 308):
        assert handler.redirect_request(req, None, code, "Found", {}, "http://other.example.test/x") is None


def test_the_dry_run_prints_only_scheme_and_host_of_the_base_url(capsys):
    env = dict(FULL, VOYAGE_BASE_URL="https://user:tok-secret@host.example/v1")
    live.main([], env=env, transport=FakeTransport())
    out = capsys.readouterr().out
    assert "tok-secret" not in out and "https://host.example" in out
