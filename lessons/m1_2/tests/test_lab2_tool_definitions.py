"""Lab 2 acceptance tests: tool definitions that follow Anthropic's tool-writing guidance.

Contract: coc_tools/definitions.py exposes TOOLS, a list of Messages API tool dicts.
The three COC tools are namespaced:  orders_get, refunds_check, refunds_issue.

These checks are a floor. They catch the mechanical faults. Whether the descriptions
actually steer the model well is what your review log and the Lab 5 eval judge.
Sources: define-tools (best practices, input_examples) and the engineering post
"Writing effective tools for AI agents".
"""
import re

from coc_tools.definitions import TOOLS

NAME_RE = re.compile(r"^[a-zA-Z0-9_-]{1,128}$")
BY_NAME = {t["name"]: t for t in TOOLS}


def sentences(s):
    return [p for p in re.split(r"(?<=[.!?])\s+", s.strip()) if p]


def check(value, schema, path="input"):
    """Tiny JSON Schema subset: type, enum, required, properties, additionalProperties."""
    kinds = {"string": str, "number": (int, float), "integer": int, "boolean": bool, "object": dict}
    t = schema.get("type")
    if t:
        assert isinstance(value, kinds[t]) and not (t in ("number", "integer") and isinstance(value, bool)), \
            "%s should be %s" % (path, t)
    if "enum" in schema:
        assert value in schema["enum"], "%s=%r not in enum" % (path, value)
    if t == "object":
        for key in schema.get("required", []):
            assert key in value, "%s missing required %s" % (path, key)
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            assert set(value) <= set(props), "%s has unknown keys" % path
        for key, sub in props.items():
            if key in value:
                check(value[key], sub, path + "." + key)


def test_the_three_namespaced_tools_exist_and_the_surface_stays_small():
    assert {"orders_get", "refunds_check", "refunds_issue"} <= set(BY_NAME)
    assert len(TOOLS) <= 5, "Fewer, more capable tools reduce selection ambiguity."


def test_names_are_valid_and_unique():
    names = [t["name"] for t in TOOLS]
    assert len(names) == len(set(names))
    assert all(NAME_RE.match(n) for n in names)


def test_every_description_has_at_least_three_sentences_and_says_what_it_does_not_do():
    for t in TOOLS:
        d = t["description"]
        assert len(sentences(d)) >= 3, t["name"] + ": aim for at least 3-4 sentences"
        assert re.search(r"\b(not|never|only)\b", d, re.I), t["name"] + ": state a limit or a when-not-to-use"


def test_every_parameter_is_described_and_the_schema_is_an_object():
    for t in TOOLS:
        schema = t["input_schema"]
        assert schema["type"] == "object"
        for pname, p in schema["properties"].items():
            assert p.get("description"), "%s.%s needs a description" % (t["name"], pname)
        for req in schema.get("required", []):
            assert req in schema["properties"]


def test_orders_get_offers_response_format_with_concise_and_detailed():
    p = BY_NAME["orders_get"]["input_schema"]["properties"]["response_format"]
    assert p["enum"] == ["concise", "detailed"]
    assert "response_format" not in BY_NAME["orders_get"]["input_schema"].get("required", [])


def test_the_write_tool_requires_idempotency_key_and_confirmation_and_says_so():
    issue = BY_NAME["refunds_issue"]
    required = set(issue["input_schema"]["required"])
    assert {"order_id", "amount_usd", "idempotency_key", "confirmed"} <= required
    assert issue["input_schema"]["properties"]["confirmed"]["type"] == "boolean"
    assert "refunds_check" in issue["description"], "Name the tool that must run first."


def test_read_and_write_are_separate_tools():
    check_desc = BY_NAME["refunds_check"]["description"].lower()
    assert "does not issue" in check_desc or "does not create" in check_desc or "read-only" in check_desc


def test_input_examples_validate_against_the_schema():
    seen = 0
    for t in TOOLS:
        for ex in t.get("input_examples", []):
            check(ex, t["input_schema"])
            seen += 1
    assert seen >= 3, "Give the format-sensitive tools at least three valid input_examples in total."
    assert "input_examples" in BY_NAME["orders_get"]


def test_no_parameter_asks_the_model_to_explain_its_reasoning():
    for t in TOOLS:
        for pname in t["input_schema"]["properties"]:
            assert pname not in ("reasoning", "thinking", "thoughts", "chain_of_thought")
