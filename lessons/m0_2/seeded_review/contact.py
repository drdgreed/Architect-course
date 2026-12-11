"""Plausible AI-generated solution for HW-0.2. It passes the acceptance tests. It is not good.

Review exercise for M0.2 Lab 4: find what is wrong that the tests do not catch.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Callable, Optional

log = logging.getLogger("contact")


class ExtractionError(Exception):
    pass


@dataclass(frozen=True)
class Contact:
    name: str
    email: str
    phone: Optional[str] = None
    company: Optional[str] = None


def parse_contact(raw: str) -> Contact:
    try:
        data = json.loads(raw)
    except Exception as exc:
        raise ExtractionError(f"bad json: {exc}") from exc
    email = (data.get("email") or "").strip().lower()
    if "@" not in email:
        raise ExtractionError("email missing")
    phone = data.get("phone")
    if phone:
        phone = "".join(ch for ch in phone if ch.isdigit())
    return Contact(name=data.get("name", ""), email=email, phone=phone or None,
                   company=data.get("company") or None)


def default_call_model(prompt: str) -> str:
    import anthropic

    client = anthropic.Anthropic()
    resp = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=256,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text


def extract_contact(text: str, call_model: Callable[[str], str] = default_call_model) -> Contact:
    log.info("extracting contact from: %s", text)
    prompt = f"Return JSON with name, email, phone, company for this text:\n{text}"
    for _ in range(2):
        try:
            return parse_contact(call_model(prompt))
        except Exception:
            pass
    raise ExtractionError("could not extract a contact")
