# Acceptance tests for HW-0.2. Offline: the model call is faked. Run with CODE_DIR pointing at your code.
import json
import os

import pytest
from contact import Contact, ExtractionError, extract_contact, parse_contact


def good(**kw):
    base = {"name": "Jordan Lee", "email": " Jordan@TechCorp.io ", "phone": None, "company": "TechCorp"}
    base.update(kw)
    return json.dumps(base)


class Fake:
    """Returns queued raw strings and records how many times it was called."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0

    def __call__(self, prompt):
        self.calls += 1
        return self.replies.pop(0)


def test_valid_contact_is_returned_and_email_normalised():
    c = extract_contact("text", call_model=Fake(good()))
    assert c == Contact(name="Jordan Lee", email="jordan@techcorp.io", phone=None, company="TechCorp")


def test_company_and_phone_are_optional():
    c = extract_contact("text", call_model=Fake(good(company=None, phone=None)))
    assert c.company is None and c.phone is None


def test_missing_email_raises_extraction_error():
    with pytest.raises(ExtractionError):
        extract_contact("text", call_model=Fake(good(email=None), good(email=None)))


def test_placeholder_email_is_rejected():
    with pytest.raises(ExtractionError):
        parse_contact(good(email="not provided"))


def test_invalid_json_is_retried_exactly_once_then_succeeds():
    fake = Fake("this is not json", good())
    assert extract_contact("text", call_model=fake).email == "jordan@techcorp.io"
    assert fake.calls == 2


def test_two_failures_raise_after_exactly_two_calls():
    fake = Fake("nope", "still nope")
    with pytest.raises(ExtractionError):
        extract_contact("text", call_model=fake)
    assert fake.calls == 2


def test_valid_first_answer_makes_one_call():
    fake = Fake(good())
    extract_contact("text", call_model=fake)
    assert fake.calls == 1


@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="live test: needs ANTHROPIC_API_KEY")
def test_live_extraction():
    text = "My name is Jordan Lee. I work at TechCorp. Reach me at jordan@techcorp.io."
    c = extract_contact(text)
    assert c.email == "jordan@techcorp.io" and c.name == "Jordan Lee"


@pytest.mark.parametrize("field,value", [("name", 123), ("email", ["a@b.co"]), ("phone", 5551234), ("company", {})])
def test_wrongly_typed_field_is_an_extraction_error_not_an_attribute_error(field, value):
    # R-M01-01: a model that returns a number or a list must reach the retry path.
    with pytest.raises(ExtractionError):
        parse_contact(good(**{field: value}))


def test_wrong_type_on_first_reply_is_retried_once():
    fake = Fake(good(name=123), good())
    assert extract_contact("text", call_model=fake).name == "Jordan Lee"
    assert fake.calls == 2
