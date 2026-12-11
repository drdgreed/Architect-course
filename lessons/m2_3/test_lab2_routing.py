"""Lab 2 acceptance tests: routing, with a safe default and composition with a chain (offline)."""
import json

import pytest

from fakes_m23 import FnClient, ScriptClient

p = pytest.importorskip("patterns", reason="patterns.py not found in LAB_DIR")


def routes(log):
    def mk(name):
        return lambda text: log.append(name) or f"{name} handled: {text}"
    return {"billing": mk("billing"), "technical": mk("technical"), "escalate": mk("escalate")}


def test_classifier_picks_the_handler_and_only_that_handler_runs():
    log = []
    c = ScriptClient([json.dumps({"route": "billing"})])
    out = p.route(c, "I was charged twice", routes(log), model="small")
    assert out["route"] == "billing" and out["fell_back"] is False and log == ["billing"]
    assert c.calls[0]["model"] == "small" and len(c.calls) == 1


@pytest.mark.parametrize("bad", ["I think it is billing", '{"route": "shipping"}', '{"nope": 1}', "[]", ""])
def test_unusable_classifier_output_falls_back_to_the_default_route(bad):
    log = []
    out = p.route(ScriptClient([bad]), "x", routes(log), model="m")
    assert out["route"] == "escalate" and out["fell_back"] is True and log == ["escalate"]


def test_json_in_a_code_fence_is_accepted():
    log = []
    out = p.route(ScriptClient(['```json\n{"route": "technical"}\n```']), "x", routes(log), model="m")
    assert out["route"] == "technical"


def test_default_must_be_a_real_route():
    with pytest.raises(ValueError):
        p.route(ScriptClient([]), "x", {"billing": lambda t: t}, model="m", default="escalate")


def test_routing_composes_with_a_chain_as_a_handler():
    """Composition: the billing route is itself a two-step chain; others stay single calls."""
    def fn(kw):
        if "Classify" in str(kw.get("system", "")):
            return json.dumps({"route": "billing"})
        return "step-out"
    client = FnClient(fn)
    chain_steps = [{"name": "a", "instruction": "A"}, {"name": "b", "instruction": "B"}]
    r = {"billing": lambda t: p.prompt_chain(client, t, chain_steps, model="m")["final"],
         "escalate": lambda t: "human"}
    out = p.route(client, "charged twice", r, model="m")
    assert out["result"] == "step-out" and len(client.calls) == 3
