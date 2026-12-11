"""Synthetic trace fixtures for M3.2. No real prompts, users or costs.

Shape: a simplified, flattened span record. Span NAMES (claude_code.interaction, claude_code.llm_request,
claude_code.tool) come from the Claude Code docs. The attribute keys used here (cost_usd, input_tokens,
output_tokens, tool_name) are teaching placeholders: check them against your own exported data and the
Monitoring reference before relying on them (see the lesson's Sources table).
"""
MS = 1_000_000


def span(trace, sid, parent, name, start_ms, dur_ms, status="ok", **attrs):
    return {
        "trace_id": trace, "span_id": sid, "parent_span_id": parent, "name": name,
        "start_ns": start_ms * MS, "end_ns": (start_ms + dur_ms) * MS, "status": status,
        "attributes": dict(attrs),
    }


def healthy_run(trace="t1", base=0, cost=0.010, dur=2000):
    return [
        span(trace, trace + "-i", None, "claude_code.interaction", base, dur, **{"session.id": "s-" + trace}),
        span(trace, trace + "-l1", trace + "-i", "claude_code.llm_request", base, dur // 2,
             cost_usd=cost, input_tokens=1200, output_tokens=300),
        span(trace, trace + "-t1", trace + "-i", "claude_code.tool", base + dur // 2, dur // 4, tool_name="Read"),
    ]


def incident_run():
    """One interaction where a subagent burns most of the money and one tool call fails."""
    t = "inc"
    return [
        span(t, "i", None, "claude_code.interaction", 0, 60000, **{"session.id": "s-inc"}),
        span(t, "l1", "i", "claude_code.llm_request", 0, 3000, cost_usd=0.02, input_tokens=2000, output_tokens=400),
        span(t, "agent", "i", "claude_code.tool", 3000, 50000, tool_name="Agent"),
        span(t, "sa-l1", "agent", "claude_code.llm_request", 3500, 20000, cost_usd=0.40, input_tokens=90000, output_tokens=2000),
        span(t, "sa-l2", "agent", "claude_code.llm_request", 24000, 20000, cost_usd=0.38, input_tokens=88000, output_tokens=1800),
        span(t, "sa-t1", "agent", "claude_code.tool", 44000, 800, status="error", tool_name="Bash"),
        span(t, "t2", "i", "claude_code.tool", 54000, 500, tool_name="Read"),
    ]
