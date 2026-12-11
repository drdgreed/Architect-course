"""CU-3.2 worked example: one flaky refund tool, four failures, four fixes.

Run it:  python3 worked_failure.py
Everything is simulated. There is no network and nothing sleeps.
"""
import json
import os
import tempfile
import time

RETRY_DELAYS = [0.5, 1.0]  # waits between three tries


class Timeout(Exception):
    pass


class Bank:
    """The payment system. It remembers every refund it really made."""

    def __init__(self):
        self.refunds = []
        self.seen_keys = {}


class FlakyRefundTool:
    """Applies the refund, then loses the reply on chosen calls. The caller sees a timeout even
    though the money moved. That is the dangerous case."""

    def __init__(self, bank, lose_reply_on=(1,)):
        self.bank, self.lose, self.calls = bank, set(lose_reply_on), 0

    def __call__(self, order_id, amount, idempotency_key=None):
        self.calls += 1
        fingerprint = (order_id, amount)
        if idempotency_key is not None and idempotency_key in self.bank.seen_keys:
            seen_fingerprint, result = self.bank.seen_keys[idempotency_key]
            if seen_fingerprint != fingerprint:  # the same key with different parameters is a conflict
                raise ValueError("idempotency key reused with different parameters")
            # the bank recognises the repeat and does nothing new
        else:
            self.bank.refunds.append((order_id, amount))
            result = {"status": "refunded", "order_id": order_id}
            if idempotency_key is not None:
                self.bank.seen_keys[idempotency_key] = (fingerprint, result)
        if self.calls in self.lose:
            raise Timeout("reply lost")
        return result


def retry(fn, attempts=3):
    """Retry on Timeout, recording the waits instead of sleeping. Returns (result, waits)."""
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    waits = []
    for i in range(attempts):
        try:
            return fn(), waits
        except Timeout:
            if i == attempts - 1:
                raise
            waits.append(RETRY_DELAYS[min(i, len(RETRY_DELAYS) - 1)])


def scenario_retry_without_idempotency():
    bank = Bank()
    tool = FlakyRefundTool(bank)
    result, waits = retry(lambda: tool("ORD-7", 40.0))
    return {"result": result["status"], "calls": tool.calls, "waits": waits, "refunds_made": len(bank.refunds)}


def scenario_retry_with_idempotency():
    bank = Bank()
    tool = FlakyRefundTool(bank)
    result, waits = retry(lambda: tool("ORD-7", 40.0, idempotency_key="req-001"))
    return {"result": result["status"], "calls": tool.calls, "waits": waits, "refunds_made": len(bank.refunds)}


class Breaker:
    """Opens after `threshold` failures in a row, stays open for `reset_after` seconds, then lets one call through."""

    def __init__(self, threshold=3, reset_after=30.0, clock=None):
        self.threshold, self.reset_after = threshold, reset_after
        self.clock = clock if clock is not None else time.monotonic
        self.failures, self.opened_at = 0, None

    @property
    def state(self):
        if self.opened_at is None:
            return "closed"
        waited = self.clock() - self.opened_at
        if waited < self.reset_after:
            return "open"
        return "half_open"

    def call(self, fn):
        if self.state == "open":
            raise RuntimeError("circuit open")
        try:
            out = fn()
        except Timeout:
            self.failures += 1
            if self.state == "half_open" or self.failures >= self.threshold:
                self.opened_at = self.clock()
            raise
        self.failures, self.opened_at = 0, None
        return out


def scenario_dead_tool(use_breaker):
    """Five customers each ask for a refund while the tool is completely down."""
    t = [0.0]
    calls = [0]

    def dead():
        calls[0] += 1
        raise Timeout("down")

    breaker = Breaker(clock=lambda: t[0])
    outcomes = []
    for _ in range(5):
        try:
            if use_breaker:
                retry(lambda: breaker.call(dead))
            else:
                retry(dead)
        except (Timeout, RuntimeError) as exc:
            outcomes.append(str(exc))
        t[0] += 1.0
    return {"tool_calls": calls[0], "breaker": breaker.state if use_breaker else None, "outcomes": outcomes}


def scenario_checkpoint():
    """A four-step job crashes at step 3. Run it again and see which steps run."""
    ran = []
    crash = {"on": True}

    def step(name):
        def fn():
            if name == "c" and crash["on"]:
                raise RuntimeError("crash in c")
            ran.append(name)
            return name.upper()
        return name, fn

    steps = [step(n) for n in "abcd"]
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "ckpt.json")
        first_error = None
        try:
            _run(steps, path)
        except RuntimeError as exc:
            first_error = str(exc)
        first_ran = list(ran)
        crash["on"] = False
        _run(steps, path)
    return {"first_error": first_error, "first_run": first_ran, "second_run": ran[len(first_ran):]}


def _run(steps, path):
    """Same pattern as reliability_basics.run_steps: write a temporary file, then rename it over the checkpoint,
    so a crash in the middle of a write never leaves a half file."""
    done = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            done = json.load(fh)
    for name, fn in steps:
        if name in done:
            continue
        done[name] = fn()
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(done, fh)
        os.replace(tmp, path)


if __name__ == "__main__":
    for title, out in [
        ("1. retry, no idempotency key", scenario_retry_without_idempotency()),
        ("2. retry, with idempotency key", scenario_retry_with_idempotency()),
        ("3. dead tool, retry only", scenario_dead_tool(False)),
        ("4. dead tool, retry inside a breaker", scenario_dead_tool(True)),
        ("5. checkpointed job", scenario_checkpoint()),
    ]:
        print(title)
        for k, v in out.items():
            print("   %-14s %s" % (k, v))
