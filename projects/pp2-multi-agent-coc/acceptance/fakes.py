"""Offline stand-ins. No network, no key."""
from __future__ import annotations

import json
from types import SimpleNamespace as NS

SMALL, MAIN = "claude-haiku-5-5", "claude-sonnet-5-5"


class FakeLLM:
    """Plays back scripted replies per role. A reply is a string, or a function of the prompt.
    Every call is recorded, and an unscripted call fails the test."""

    def __init__(self, in_tok=100, out_tok=20, **scripts):
        self.scripts = {role: list(v) if isinstance(v, (list, tuple)) else [v] for role, v in scripts.items()}
        self.calls = []
        self.in_tok, self.out_tok = in_tok, out_tok

    def complete(self, *, role, system, prompt, max_tokens=1024):
        self.calls.append({"role": role, "system": system, "prompt": prompt, "max_tokens": max_tokens})
        queue = self.scripts.get(role)
        if not queue:
            raise AssertionError("unscripted model call for role %r" % role)
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        text = item(prompt) if callable(item) else item
        return NS(text=text, input_tokens=self.in_tok, output_tokens=self.out_tok,
                  model=SMALL if role == "route" else MAIN)

    @property
    def roles(self):
        return [c["role"] for c in self.calls]


class FakeClient:
    """Mimics client.messages.create for the llm wrapper tests."""

    def __init__(self, text="ok", in_tok=11, out_tok=7):
        self.calls, self.messages = [], self
        self._reply = NS(content=[NS(type="text", text=text)], usage=NS(input_tokens=in_tok, output_tokens=out_tok))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self._reply


def route(intent, confidence=0.95):
    return json.dumps({"intent": intent, "confidence": confidence})


def plan(*steps):
    return json.dumps({"steps": [{"worker": w, "task": t} for w, t in steps]})
