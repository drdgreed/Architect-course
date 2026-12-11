"""Provided helpers for ST-PP3.1: a small worker, failure-injecting transports and a simulated clock. Do not edit. (Edited after the code review: `InvalidInput` and the `transient` marker.)

"A2A-style" in this pack means a message-passing contract with an agent card, task ids, task states and a
byte-level wire format. It is NOT a claim of conformance to the A2A protocol: the course has no official
source for that protocol and treats it as concept only (lesson M2.5, UNVERIFIED).
"""

KB = {
    "kb-001": "Returns are accepted within 30 days of delivery.",
    "kb-002": "Standard shipping takes 3 to 5 business days.",
    "kb-003": "Refunds over 25 dollars need approval.",
}


class TransientError(Exception):
    """A temporary failure inside the worker: safe to retry. The `transient` marker is what the service looks for,
    not the class name."""
    transient = True


class InvalidInput(ValueError):
    """A caller mistake. The `invalid_input` marker is what the service looks for: a plain ValueError from a bug in
    the handler must NOT be reported as the caller's fault or leak its text."""
    invalid_input = True


class KnowledgeHandler(object):
    """The worker logic. The same object serves the local call and the remote call, which is what ST-PP3.1 tests."""

    def __init__(self):
        self.calls = 0
        self.fail_next = 0

    def __call__(self, skill, payload, trace_id):
        self.calls += 1
        if self.fail_next:
            self.fail_next -= 1
            raise TransientError("backend busy")
        if skill == "kb_search":
            q = payload.get("query")
            if not isinstance(q, str) or not q.strip():
                raise InvalidInput("query is required")
            words = q.lower().split()
            hits = sorted(k for k, v in KB.items() if any(w in v.lower() for w in words))
            return {"hits": hits, "trace_id": trace_id}
        if skill == "kb_faq":
            return {"answer": KB["kb-002"], "trace_id": trace_id}
        raise KeyError(skill)


class SimClock(object):
    def __init__(self, t=1000.0):
        self.t, self.sleeps = t, []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s

    def advance(self, s):
        self.t += s


class FlakyTransport(object):
    """Wrap a transport. fail_first: raise before the service sees the message. drop_response_first: the service
    handles the message, then the reply is lost, which is the case that makes idempotency matter."""

    def __init__(self, inner, fail_first=0, drop_response_first=0, exc=TimeoutError):
        self.inner, self.fail_first, self.drop_response_first, self.exc = inner, fail_first, drop_response_first, exc
        self.sent = 0

    def send(self, raw):
        self.sent += 1
        if self.fail_first > 0:
            self.fail_first -= 1
            raise self.exc("simulated network failure")
        out = self.inner.send(raw)
        if self.drop_response_first > 0:
            self.drop_response_first -= 1
            raise self.exc("simulated lost response")
        return out
