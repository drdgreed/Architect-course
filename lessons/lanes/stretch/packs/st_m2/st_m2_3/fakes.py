"""Offline stand-ins for ST-2.3: a specialist worker, a scripted transport, a fake clock and a fake budget."""
import json


class SpecialistWorker:
    """Stands in for PP-2's policy_agent. Same interface: name, run(task, ctx) -> six-key dict."""
    name = "policy_agent"

    def __init__(self, mode="ok"):
        self.mode, self.runs = mode, []

    def run(self, task, ctx):
        self.runs.append((task, dict(ctx)))
        if self.mode == "raise":
            raise RuntimeError("secret internal detail: db password")
        if self.mode == "malformed":
            return {"agent": self.name, "ok": True}
        if self.mode == "bad_confidence":
            return {"agent": self.name, "ok": True, "answer": "x", "confidence": 7, "needs_human": False, "data": {}}
        q = task.get("question", "")
        return {"agent": self.name, "ok": True, "answer": "Policy says: " + q, "confidence": 0.9,
                "needs_human": False, "data": {"sources": ["returns-policy.md"]}}


class FakeClock:
    def __init__(self):
        self.t, self.sleeps = 0.0, []

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


class ScriptedTransport:
    """Each script item is an Exception to raise, a (status, payload) pair, or ("raw", status, bytes).
    The last item repeats. Every request is recorded. `cost_s` advances the fake clock per call."""

    def __init__(self, script, clock=None, cost_s=0.0):
        self.script, self.requests, self.clock, self.cost_s = list(script), [], clock, cost_s

    def request(self, method, path, body=None, headers=None, timeout=None):
        self.requests.append({"method": method, "path": path, "body": body, "headers": headers, "timeout": timeout})
        if self.clock:
            self.clock.t += self.cost_s
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, Exception):
            raise item
        if item[0] == "raw":
            return item[1], item[2]
        return item[0], json.dumps(item[1]).encode()


def good_reply(task_id, name="policy_agent", answer="ok"):
    return 200, {"task_id": task_id, "result": {"agent": name, "ok": True, "answer": answer, "confidence": 0.9,
                                                  "needs_human": False, "data": {}}}


class FakeBudget:
    def __init__(self, turns=10):
        self.turns, self.limit = 0, turns

    def start_turn(self):
        if self.turns >= self.limit:
            raise RuntimeError("turn cap")
        self.turns += 1
