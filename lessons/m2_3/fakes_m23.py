"""Offline stand-ins for the Anthropic client, used by the M2.3 acceptance tests. Thread-safe."""
from __future__ import annotations

import threading
from types import SimpleNamespace as NS


def text(t):
    return NS(type="text", text=t)


def reply(t, in_tok=50, out_tok=10):
    return NS(stop_reason="end_turn", content=[text(t)], usage=NS(input_tokens=in_tok, output_tokens=out_tok))


class FnClient:
    """fn(kwargs) -> str (reply text). Records every request. Safe to call from threads."""

    def __init__(self, fn):
        self.fn, self.calls, self._lock = fn, [], threading.Lock()
        self.messages = self

    def create(self, **kwargs):
        with self._lock:
            self.calls.append(kwargs)
        out = self.fn(kwargs)
        if isinstance(out, Exception):
            raise out
        return reply(out)


class ScriptClient(FnClient):
    """Plays back reply texts in order."""

    def __init__(self, texts):
        self.texts = list(texts)

        def fn(_):
            if not self.texts:
                raise AssertionError("more model calls than the test scripted")
            return self.texts.pop(0)
        super().__init__(fn)


def prompt_of(kwargs) -> str:
    """All user-visible text in a request, for simple substring routing in tests."""
    out = [str(kwargs.get("system", ""))]
    for m in kwargs["messages"]:
        c = m["content"]
        out.append(c if isinstance(c, str) else " ".join(b.get("text", "") for b in c))
    return "\n".join(out)
