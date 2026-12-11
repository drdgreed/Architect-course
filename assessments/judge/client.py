"""
client.py -- thin, injectable Claude client for the MP-6 judge.

Everything in the judge library talks to a "client": any object with

    complete(system: str, user: str, model: str, max_tokens: int) -> str

Tests pass a fake with that one method. Production code uses
AnthropicJudgeClient, which imports the `anthropic` package lazily so that
importing this library never needs the package, a key or the network.

Facts used here, and where they come from (re-check before relying on them):
  * Model IDs: `claude-haiku-5-5` is the smallest current tier and the one the
    M1.1 labs and the PP-1 README use; `claude-sonnet-5-5` is the mid tier
    (M0.1). Source: course lessons. Look up current IDs on the Anthropic models
    page before pinning (the PP-1 README says the same).
  * Sampling parameters (`temperature`, `top_p`, `top_k`) return a 400 on
    Claude Sonnet 5.5 and must be removed on Haiku 5.5 (M0.1, Sonnet 5.5 and
    Haiku 5.5 migration guides). This client never sends them. Consistency
    comes from a fixed rubric, a fixed prompt, a pinned model ID, a structured
    reply and the order-swap and drift checks in this package.
  * Prefill is rejected on Haiku 5.5 (M1.1 sources). This client does not use
    it; the judge asks for JSON in the user turn and parses defensively.
  * Reply text is read from `text` blocks by type, never `content[0]`
    (M1.1 review point).
  * UNVERIFIED: how structured outputs behave on a refusal or a max_tokens
    cutoff (M1.1 marks this UNVERIFIED). The judge therefore validates every
    reply itself and treats a bad reply as "unknown", not as a score.
"""

from __future__ import annotations

import os
from typing import Any, Optional

# The PP-1 README says to set the judge model in CLAUDE_JUDGE_MODEL.
JUDGE_MODEL_ENV = "CLAUDE_JUDGE_MODEL"
DEFAULT_JUDGE_MODEL = "claude-haiku-5-5"  # from lessons; re-check the models page
DEFAULT_MAX_TOKENS = 2000  # headroom: thinking, if ever enabled, counts toward this


def resolve_model(model: Optional[str] = None) -> str:
    """Explicit argument, then CLAUDE_JUDGE_MODEL, then the course default."""
    return model or os.environ.get(JUDGE_MODEL_ENV) or DEFAULT_JUDGE_MODEL


def text_from_blocks(content: Any) -> str:
    """Join the text of every `text` block. Ignores thinking and tool blocks."""
    if isinstance(content, str):
        return content
    parts = []
    for blk in content or []:
        btype = blk.get("type") if isinstance(blk, dict) else getattr(blk, "type", None)
        if btype == "text":
            txt = blk.get("text") if isinstance(blk, dict) else getattr(blk, "text", "")
            parts.append(txt or "")
    return "".join(parts)


class AnthropicJudgeClient:
    """Real client. Needs `anthropic` installed and ANTHROPIC_API_KEY set."""

    def __init__(self, api_key: Optional[str] = None, sdk_client: Any = None):
        self._api_key = api_key
        self._sdk = sdk_client  # injectable; created lazily when absent

    def _sdk_client(self) -> Any:
        if self._sdk is None:
            try:
                import anthropic  # lazy: only when a real call is made
            except ImportError as exc:  # pragma: no cover - environment dependent
                raise RuntimeError(
                    "The `anthropic` package is not installed. Install it, or "
                    "pass a fake client for offline use."
                ) from exc
            self._sdk = (
                anthropic.Anthropic(api_key=self._api_key)
                if self._api_key
                else anthropic.Anthropic()
            )
        return self._sdk

    def complete(self, system: str, user: str, model: str,
                 max_tokens: int = DEFAULT_MAX_TOKENS) -> str:
        # No temperature, top_p or top_k: rejected on current models.
        # Judged text goes in the user turn only; `system` holds our rules.
        resp = self._sdk_client().messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return text_from_blocks(getattr(resp, "content", ""))
