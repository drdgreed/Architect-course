"""CU-1.1 acceptance tests: validating JSON by hand. Offline."""
import json

import pytest

from schema_check import check_reply, is_type, validate

SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string", "enum": ["REFUND_ELIGIBLE", "EXCHANGE_ONLY", "INSUFFICIENT_INFO"]},
        "reason": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["category", "reason"],
    "additionalProperties": False,
}
GOOD = {"category": "EXCHANGE_ONLY", "reason": "Opened electronics are exchange only.", "confidence": 0.8}


@pytest.mark.parametrize("value,type_name,expected", [
    ("a", "string", True), (1, "string", False),
    (3, "integer", True), (3.5, "integer", False), (True, "integer", False),
    (3, "number", True), (3.5, "number", True), (False, "number", False),
    (True, "boolean", True), (1, "boolean", False),
    ({}, "object", True), ([], "object", False),
    ([], "array", True), ((), "array", False),
    (None, "null", True), (0, "null", False),
])
def test_is_type(value, type_name, expected):
    assert is_type(value, type_name) is expected


def test_unknown_type_name_is_an_error_not_false():
    with pytest.raises(ValueError):
        is_type(1, "float")


def test_valid_value_has_no_errors():
    assert validate(GOOD, SCHEMA) == []


def test_missing_required_field_is_named():
    errs = validate({"category": "EXCHANGE_ONLY"}, SCHEMA)
    assert len(errs) == 1 and "reason" in errs[0] and "missing" in errs[0]


def test_enum_violation_names_the_path():
    errs = validate(dict(GOOD, category="MAYBE"), SCHEMA)
    assert len(errs) == 1 and errs[0].startswith("$.category")


def test_wrong_type_names_the_path_and_stops_there():
    errs = validate(dict(GOOD, reason=7), SCHEMA)
    assert errs == ["$.reason: expected string"]


def test_extra_field_rejected_when_additional_properties_false():
    errs = validate(dict(GOOD, note="x"), SCHEMA)
    assert len(errs) == 1 and "note" in errs[0]


def test_extra_field_allowed_when_the_schema_does_not_forbid_it():
    loose = dict(SCHEMA)
    loose.pop("additionalProperties")
    assert validate(dict(GOOD, note="x"), loose) == []


def test_number_bounds():
    assert validate(dict(GOOD, confidence=1.5), SCHEMA)
    assert validate(dict(GOOD, confidence=-0.1), SCHEMA)
    assert validate(dict(GOOD, confidence=1), SCHEMA) == []


def test_a_boolean_is_not_a_number_for_confidence():
    assert validate(dict(GOOD, confidence=True), SCHEMA)


def test_several_problems_are_all_reported():
    errs = validate({"category": "MAYBE", "note": 1}, SCHEMA)
    assert len(errs) == 3  # bad enum, missing reason, unexpected note


def test_array_items_are_checked_with_an_index_in_the_path():
    schema = {"type": "object", "properties": {"ids": {"type": "array", "items": {"type": "string"}}}}
    errs = validate({"ids": ["a", 2, "c"]}, schema)
    assert errs == ["$.ids[1]: expected string"]


def test_top_level_type_is_checked():
    assert validate([1], SCHEMA) == ["$: expected object"]


def test_check_reply_accepts_good_json():
    parsed, errs = check_reply(json.dumps(GOOD), SCHEMA)
    assert errs == [] and parsed == GOOD


def test_check_reply_rejects_text_that_is_not_json():
    parsed, errs = check_reply("The answer is EXCHANGE_ONLY.", SCHEMA)
    assert parsed is None and errs


def test_check_reply_rejects_truncated_json():
    parsed, errs = check_reply('{"category": "EXCHANGE_ONLY", "rea', SCHEMA)
    assert parsed is None and errs


def test_check_reply_looks_at_stop_reason_before_parsing():
    # The text is perfectly valid, but the reply was cut off: do not trust it.
    parsed, errs = check_reply(json.dumps(GOOD), SCHEMA, stop_reason="max_tokens")
    assert parsed is None and "max_tokens" in errs[0]
    parsed, errs = check_reply(json.dumps(GOOD), SCHEMA, stop_reason="refusal")
    assert parsed is None and "refusal" in errs[0]


def test_check_reply_returns_the_schema_errors_for_valid_json_of_the_wrong_shape():
    parsed, errs = check_reply('{"category": "MAYBE", "reason": "x"}', SCHEMA)
    assert parsed is None and errs[0].startswith("$.category")


# R2-lanes-a-07: NaN, a bool that equals an enum member, and a deeply nested reply.
def test_nan_and_infinity_are_not_valid_json_numbers():
    for raw in ('{"category": "EXCHANGE_ONLY", "reason": "x", "confidence": NaN}',
                '{"category": "EXCHANGE_ONLY", "reason": "x", "confidence": Infinity}'):
        parsed, errors = check_reply(raw, SCHEMA)
        assert parsed is None and errors == ["reply is not valid JSON"]


def test_a_bool_is_not_an_enum_member_that_equals_it():
    assert validate(False, {"enum": [0, 1]}) != []
    assert validate(True, {"enum": [1]}) != []
    assert validate(1, {"enum": [1.0, 2]}) == []
    assert validate([True], {"enum": [[1]]}) != []


def test_deep_nesting_returns_an_error_not_an_exception():
    parsed, errors = check_reply("[" * 100000, SCHEMA)
    assert parsed is None and errors
    assert check_reply("x" * 2_000_000, SCHEMA)[1]
