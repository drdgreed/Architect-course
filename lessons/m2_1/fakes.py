"""Offline stand-ins for the Anthropic client. Used by the M2.1 acceptance tests.

The fake mimics only what the lab needs: client.messages.create(**kwargs) returning an
object with stop_reason, content blocks and usage. No network, no key.
"""
from __future__ import annotations

from types import SimpleNamespace as NS


def text(t):
    return NS(type="text", text=t)


def tool_use(id_, name, **inp):
    return NS(type="tool_use", id=id_, name=name, input=inp)


def reply(*blocks, stop_reason=None, in_tok=100, out_tok=20):
    if stop_reason is None:
        stop_reason = "tool_use" if any(b.type == "tool_use" for b in blocks) else "end_turn"
    return NS(stop_reason=stop_reason, content=list(blocks),
              usage=NS(input_tokens=in_tok, output_tokens=out_tok))


class FakeClient:
    """Plays back a scripted list of replies and records every request."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []
        self.messages = self  # so client.messages.create(...) works

    def create(self, **kwargs):
        # snapshot the message list: the caller keeps appending to it
        snap = dict(kwargs)
        snap["messages"] = list(kwargs["messages"])
        self.calls.append(snap)
        if not self.script:
            raise AssertionError("agent made more model calls than the test scripted")
        return self.script.pop(0)
