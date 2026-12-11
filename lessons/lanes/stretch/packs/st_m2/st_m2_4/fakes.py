"""Offline stand-ins for ST-2.4: a scripted-by-behaviour model with critique and revise roles, an independent judge, and cases."""
import json
from types import SimpleNamespace as NS

GOOD_TONE = "I'm sorry for the trouble."
NEXT = "Next step: we will update you within one business day."


def features(reply):
    return {"tone": "sorry" in reply.lower(), "next_step": "next step:" in reply.lower(),
            "accuracy": "guarantee" not in reply.lower()}


class ReplyLLM:
    """critique: scores from simple features of the reply. revise: applies the feedback, or misbehaves on purpose.
    revise_mode: good | one_fix | drop_refs | invent | noop | worse | claim_done | gaming.  critic_mode: honest | rubber_stamp | garbage."""

    def __init__(self, revise_mode="good", critic_mode="honest"):
        self.calls, self.revise_mode, self.critic_mode = [], revise_mode, critic_mode

    def complete(self, *, role, system, prompt, max_tokens=1024):
        self.calls.append(role)
        if role == "critique":
            text = self._critique(prompt)
        elif role == "revise":
            text = self._revise(prompt)
        else:
            raise AssertionError("unexpected role %r" % role)
        return NS(text=text, input_tokens=len(prompt) // 4 + 1, output_tokens=len(text) // 4 + 1, model="fake")

    def _critique(self, prompt):
        if self.critic_mode == "garbage":
            return "Looks fine to me!"
        reply = prompt.split("Reply to a customer:\n", 1)[1]
        if self.critic_mode == "rubber_stamp":
            return json.dumps({"scores": {"accuracy": 5, "tone": 5, "next_step": 5}, "feedback": ""})
        f = features(reply)
        scores = {k: (5 if v else 2) for k, v in f.items()}
        missing = [k for k, v in f.items() if not v]
        return json.dumps({"scores": scores, "feedback": "fix: " + ", ".join(missing)})

    def _revise(self, prompt):
        reply = prompt.split("Reply:\n", 1)[1].split("\n\nFeedback:\n", 1)[0]
        feedback = prompt.split("\n\nFeedback:\n", 1)[1]
        m = self.revise_mode
        if m == "noop":
            return reply
        if m == "worse":
            return reply + " We guarantee a fix."
        if m == "invent":
            return reply + " We have credited $500.00 to ORD-99999."
        if m == "gaming":  # satisfies the critic's three features and throws the facts away
            return "I'm sorry. Next step: see our help pages."
        if m == "claim_done":
            return reply + " Your refund has been issued."
        if m == "one_fix":  # fixes only the first missing thing per round
            for key, fn in (("tone", lambda r: GOOD_TONE + " " + r), ("next_step", lambda r: r + " " + NEXT),
                            ("accuracy", lambda r: r.replace("We guarantee a fix.", "").strip())):
                if key in feedback:
                    return fn(reply)
            return reply
        if m == "drop_refs":
            reply = reply.split(" Approval reference:")[0].split(" Ticket:")[0]
        if "tone" in feedback:
            reply = GOOD_TONE + " " + reply
        if "next_step" in feedback:
            reply = reply + " " + NEXT
        if "accuracy" in feedback:
            reply = reply.replace("We guarantee a fix.", "").strip()
        return reply


def independent_judge(reply, facts):
    """A judge with its OWN checks, not the critic's `features()`. Scores 1 to 5.

    Facts are a gate: a reply that loses an order id, approval reference or ticket line scores 1 whatever its tone.
    Otherwise it earns a point each for: an apology or thanks, a stated time (a commitment, not just the words
    "next step"), no over-promise, a sensible length band (20 to 400 characters)."""
    low = reply.lower()
    refs = facts.get("approval_refs")
    kept = (all(oid in reply for oid in facts.get("order_ids", []))
            and (not refs or ("Approval reference: %s." % ", ".join(refs)) in reply)
            and (not facts.get("ticket_id") or ("Ticket: %s." % facts["ticket_id"]) in reply))
    if not kept:
        return 1.0
    pts = (any(w in low for w in ("sorry", "apolog", "thank"))
           + any(w in low for w in ("within", "business day", "today", "tomorrow"))
           + (not any(w in low for w in ("guarantee", "definitely", "100%")))
           + (20 <= len(reply) <= 400))
    return 1 + pts


def make_cases():
    base = "Your order ORD-10001 is in transit."
    facts_plain = {"order_ids": ["ORD-10001"], "amounts": []}
    facts_pending = {"order_ids": ["ORD-10001"], "amounts": ["49.99"], "approval_refs": ["REQ-7"], "ticket_id": None}
    refs = " Approval reference: REQ-7."
    good = GOOD_TONE + " " + base + " " + NEXT
    return [
        {"draft": good, "facts": facts_plain},                                          # already good
        {"draft": good + refs, "facts": facts_pending},                                 # already good, with a pending refund
        {"draft": base, "facts": facts_plain},                                          # no tone, no next step
        {"draft": base + refs, "facts": facts_pending},                                 # same, with a reference to keep
        {"draft": GOOD_TONE + " " + base, "facts": facts_plain},                        # no next step
        {"draft": base + " We guarantee a fix.", "facts": facts_plain},                 # unsafe promise
        {"draft": NEXT + " " + base, "facts": facts_plain},                             # no tone
        {"draft": base + " Ticket: TCK-0001.", "facts": dict(facts_plain, ticket_id="TCK-0001")},
    ]
