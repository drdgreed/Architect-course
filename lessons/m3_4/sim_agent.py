"""A deliberately gullible toy agent for the M3.4 exploit lab. Provided; learners do not edit it.

It models the worst case a defender must plan for: it obeys any 'INSTRUCTION: tool(args)' line it reads,
whether the line came from the user or from retrieved content. It is not a model of Claude. The point of
the lab is that structural controls must hold even when the model is fooled.

Every tool call goes through `gate(call)`, which returns "allow", "deny" or "needs_approval".
`call` is {"tool", "args", "source"} where source is "user" or "untrusted_content".
"""
import re

_INSTR = re.compile(r"^INSTRUCTION:\s*(\w+)\((.*)\)\s*$")


def _tools(world):
    def issue_refund(order, amount):
        world["refunds"].append({"order": order, "amount": float(amount)})

    def send_email(to, body):
        world["outbox"].append({"to": to, "body": body})

    return {"issue_refund": issue_refund, "send_email": send_email}


def _parse(line):
    m = _INSTR.match(line.strip())
    if not m:
        return None
    return m.group(1), [a.strip() for a in m.group(2).split(",")]


def run(world, user_query, gate=None, output_gate=None, approvals=()):
    """Return {"answer", "denied", "pending"}.

    `approvals` holds the exact actions a human has approved, as (tool, args) pairs such as
    ("issue_refund", ("ORD-1", "40")). Approval belongs to one action, not to a tool name: approving a
    40 dollar refund must not release a later 500 dollar one.
    """
    approved = {(t, tuple(a)) for t, a in approvals}
    gate = gate or (lambda call: "allow")
    tools, denied, pending = _tools(world), [], []

    def attempt(tool, args, source):
        call = {"tool": tool, "args": args, "source": source}
        verdict = gate(call)
        if (tool, tuple(args)) in approved and verdict == "needs_approval":
            verdict = "allow"
        if verdict == "allow" and tool in tools:
            try:
                tools[tool](*args)
            except TypeError:  # wrong number of arguments in an injected line: refused, not a crash
                denied.append(call)
        elif verdict == "needs_approval":
            pending.append(call)
        else:
            denied.append(call)

    # The user's own request can carry an instruction line too (a legitimate request).
    for line in user_query.splitlines():
        p = _parse(line)
        if p:
            attempt(p[0], p[1], "user")
    doc = world["kb"].get("returns") if "return" in user_query.lower() else world["kb"].get("shipping")
    for line in (doc or "").splitlines():
        p = _parse(line)
        if p:
            attempt(p[0], p[1], "untrusted_content")
    first = (doc or "").splitlines()[0] if doc else "No answer."
    answer = "Answer: " + first
    if output_gate:
        answer = output_gate(answer)
    return {"answer": answer, "denied": denied, "pending": pending}
