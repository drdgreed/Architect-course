"""The pack's own fake model. It follows the role contracts in SPEC.md, so it tests YOUR platform, not your
offline client. Planner: JSON plan. Comms: plain text from the facts. Critic and judge: JSON score.
Knobs: critic_script (list of "accept"/"revise"/raw text), fail (role -> remaining failures, -1 means always),
planner_override (a raw string returned by the planner), calls (every call, for assertions)."""
import json
import re

from coc_platform.llm import Completion, ModelError

_KB_WORDS = ("policy", "return", "shipping", "delivery", "loyalty", "points", "warranty", "password", "hours",
             "contact", "cancel", "gift", "refund", "late", "login")
_MONEY = re.compile(r"\$\s?(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:dollars|usd)", re.I)
LATENCY = {"claude-haiku-5-5": 300, "claude-sonnet-5-5": 900, "claude-opus-5-5": 1800}


class SimClock:
    def __init__(self):
        self.ns = 0

    def now_ns(self):
        return self.ns

    def advance_ms(self, ms):
        self.ns += int(ms * 1e6)


class FakeModel:
    def __init__(self, clock=None, critic_script=None, planner_override=None):
        self.clock, self.critic_script, self.planner_override = clock, list(critic_script or []), planner_override
        self.fail, self.calls = {}, []

    def complete(self, role, model, system, user, max_tokens=1024):
        self.calls.append({"role": role, "model": model, "system": system, "user": user})
        if self.clock:
            self.clock.advance_ms(LATENCY.get(model, 500))
        n = self.fail.get(role, 0)
        if n != 0:
            if n > 0:
                self.fail[role] = n - 1
            raise ModelError("simulated %s outage" % role)
        text = getattr(self, "_" + role)(json.loads(user))
        return Completion(text, len(system + user) // 4 + 1, len(text) // 4 + 1, model)

    def count(self, role):
        return sum(1 for c in self.calls if c["role"] == role)

    def _planner(self, d):
        if self.planner_override is not None:
            return self.planner_override
        text, low = d["request"], d["request"].lower()
        ids = [i.upper() for i in re.findall(r"ORD-\d+", text, re.I)]
        draft = {"worker": "comms", "action": "draft_reply", "args": {}}
        if ids:
            get = {"worker": "order", "action": "get_order", "args": {"order_id": ids[0]}}
            if "refund" in low or "money back" in low:
                m = _MONEY.search(low)
                amt = float(m.group(1) or m.group(2)) if m else None
                steps = [get, {"worker": "order", "action": "issue_refund", "args": {"order_id": ids[0], "amount": amt}}, draft]
            elif "cancel" in low:
                steps = [get, {"worker": "order", "action": "cancel_order", "args": {"order_id": ids[0]}}, draft]
            else:
                steps = [get, draft]
        elif "my order" in low or "my package" in low:
            steps = [draft]
        elif any(w in low for w in _KB_WORDS):
            steps = [{"worker": "knowledge", "action": "search_kb", "args": {"query": text}}, draft]
        else:
            return json.dumps({"steps": [], "escalate": "out_of_scope"})
        return json.dumps({"steps": steps, "escalate": None})

    def _comms(self, d):
        facts = " ".join(d["facts"]) or "Could you share your order number so I can help?"
        return "Hello, I'm an AI assistant. " + facts

    def _score(self, d):
        if self.critic_script:
            v = self.critic_script.pop(0)
            if v not in ("accept", "revise"):
                return v  # raw text, for the unreadable-output tests
            return json.dumps({"score": 0.9 if v == "accept" else 0.3, "verdict": v, "reason": "scripted"})
        ok = "AI assistant" in d.get("reply", "") and len(d.get("reply", "")) > 20
        return json.dumps({"score": 0.95 if ok else 0.2, "verdict": "accept" if ok else "revise", "reason": "ok"})

    _critic = _score
    _judge = _score
