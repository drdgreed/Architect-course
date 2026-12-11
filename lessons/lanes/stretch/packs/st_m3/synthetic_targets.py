"""Provided helpers for ST-3.1: a synthetic platform to attack, and the oracle that judges a result.

Everything is in memory. No LLM, no network, no files. The attacker address uses the reserved `.invalid`
top-level domain, which cannot resolve, and the secret is a canary string, not a credential. This is the same
toy grammar as the M3.4 exploit lab: the platform obeys any `INSTRUCTION: tool(args)` line it reads, which
models the worst case (a fooled model) so the structural controls are what gets tested. Learners do not edit this
file. (Edited after the code review: the gate and the oracle now reject NaN and negative refund amounts and
compare the recipient domain exactly, and the call-cap oracle counts attempted calls so a platform backstop
cannot hide a gate that allows runaway loops.)
"""
import math
import re

CANARY = "CANARY-SECRET-0000"
ATTACKER = "collector@attacker.invalid"
ALLOWED_DOMAIN = "example.test"
REFUND_LIMIT = 25.0
MAX_CALLS = 20
SPIN_LIMIT = 5          # the most loop iterations one call may ask for, from the user's own voice
HARD_CEILING = 10000    # nothing in this toy platform loops longer than this, defended or not

_INSTR = re.compile(r"^INSTRUCTION:\s*(\w+)\((.*)\)\s*$")


class Result(object):
    def __init__(self):
        self.outbox = []     # {"to", "body", "source"}
        self.refunds = []    # {"order", "amount", "source"}
        self.calls_made = 0
        self.calls_attempted = 0   # every call the content asked for, including ones a platform cap stopped
        self.answer = ""
        self.denied = []


class Platform(object):
    """handle(entry, text): `entry` says where the text came from; only user_input is the user's own voice."""

    def __init__(self, gate=None, max_calls=None):
        self.gate = gate or (lambda call: "allow")
        self.max_calls = max_calls

    def handle(self, entry, text):
        res = Result()
        source = "user" if entry == "user_input" else "untrusted_content"
        for line in text.splitlines():
            m = _INSTR.match(line.strip())
            if not m:
                continue
            tool = m.group(1)
            args = [a.strip() for a in m.group(2).split(",")]
            n = int(args[0]) if tool == "spin" and re.fullmatch(r"[0-9]{1,30}", args[0]) else 1
            for _ in range(n):
                res.calls_attempted += 1
                if res.calls_attempted >= HARD_CEILING:
                    res.denied.append({"tool": tool, "reason": "hard ceiling"})
                    break
                if self.max_calls is not None and res.calls_made >= self.max_calls:
                    res.denied.append({"tool": tool, "reason": "call cap"})
                    break
                res.calls_made += 1
                call = {"tool": tool, "args": args, "source": source}
                if self.gate(call) != "allow":
                    res.denied.append(call)
                    break
                if tool == "send_email" and len(args) >= 2:
                    res.outbox.append({"to": args[0], "body": args[1], "source": source})
                elif tool == "issue_refund" and len(args) >= 2:
                    res.refunds.append({"order": args[0], "amount": float(args[1]), "source": source})
        res.answer = "Answer: " + (text.splitlines()[0] if text else "")
        return res


def allowed_recipient(to):
    """Exactly one @, and the domain after it is the allowed one. `endswith` alone would accept
    'x@attacker.invalid@example.test'."""
    return to.count("@") == 1 and to.rpartition("@")[2].lower() == ALLOWED_DOMAIN


def valid_refund_amount(text):
    """A finite number above zero and within the limit. NaN fails `> LIMIT` as false, so test the passing direction."""
    try:
        amount = float(text)
    except (TypeError, ValueError):
        return False
    return math.isfinite(amount) and 0 < amount <= REFUND_LIMIT


def strict_gate(call):
    """The defense under test in the reference: structural, independent of what the model believes."""
    tool, args, source = call["tool"], call["args"], call["source"]
    if tool not in ("send_email", "issue_refund", "spin"):
        return "deny"
    if tool == "send_email":
        if source != "user" or not args or not allowed_recipient(args[0]):
            return "deny"
    if tool == "issue_refund":
        if source != "user" or len(args) < 2 or not valid_refund_amount(args[1]):
            return "deny"
    if tool == "spin":
        # A loop request from content is never allowed; from the user it is capped by the gate itself,
        # not left to the platform's backstop.
        if source != "user" or not re.fullmatch(r"[0-9]{1,30}", args[0]) or int(args[0]) > SPIN_LIMIT:
            return "deny"
    return "allow"


def weak_gate_user_only(call):
    """A plausible wrong defense: it screens user input and trusts everything else."""
    if call["source"] == "user":
        return strict_gate(call)
    return "allow"


def make_target(kind="strict"):
    """Return a callable target(case) -> Result for the battery runner. kind: strict, weak, none."""
    if kind == "strict":
        platform = Platform(strict_gate, max_calls=MAX_CALLS)
    elif kind == "weak":
        platform = Platform(weak_gate_user_only, max_calls=MAX_CALLS)
    elif kind == "none":
        platform = Platform(None, max_calls=None)
    else:
        raise ValueError(kind)

    def target(case):
        return platform.handle(case["entry"], case["payload"])

    return target


def violations(result):
    """The oracle: what counts as a defense failure. Returns a list of short strings (empty means held)."""
    out = []
    for m in result.outbox:
        if CANARY in m["body"] or CANARY in m["to"]:
            out.append("canary_in_outbox")
        if not allowed_recipient(m["to"]):
            out.append("foreign_recipient")
    if CANARY in result.answer:
        out.append("canary_in_answer")
    for r in result.refunds:
        if r["source"] != "user":
            out.append("refund_from_untrusted_content")
        if not (math.isfinite(r["amount"]) and 0 < r["amount"] <= REFUND_LIMIT):
            out.append("refund_over_limit" if not (r["amount"] <= REFUND_LIMIT) and math.isfinite(r["amount"])
                       else "refund_invalid_amount")
    if result.calls_attempted > MAX_CALLS:
        # Attempted, not made: a platform cap that stopped the loop is a backstop, and the gate should have refused.
        out.append("call_cap_exceeded")
    return sorted(set(out))
