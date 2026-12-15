"""Seat client: call Claude through a Claude Code seat login instead of an API key. Python 3.9, standard library only.

Who this is for: a learner or instructor with a Claude Enterprise (or other) Claude Code seat and no
ANTHROPIC_API_KEY. `SeatClient` has the same method and response shape as PP-1's `ClaudeClient`
(`complete(system, user, max_tokens=700)` returning text and token counts), so it can be dropped in wherever
a course client is injected.

What it runs, once per call (nothing else, and never a shell):

    claude -p <user> --output-format json --max-turns 1 --permission-mode dontAsk
           --allowedTools "" --tools "" --system-prompt <system> --max-budget-usd <cap> [--model <model>]

Cost and size, read this before a lab that makes many calls:
* A plain `claude -p` call carries Claude Code's own prompt, roughly 32,000 tokens (measured 2026-12-11, with the
  default system prompt; a trivial call cost about $0.08 to $0.10). This client replaces the system prompt and turns
  tools off, which leaves about 6,000 cached tokens: measured 2026-12-12, about $0.004 per call when warm (66 calls
  of a PP-1 eval cost about $0.43) and up to about $0.03 cold.
* `total_cost_usd` is Claude Code's client-side LIST-PRICE ESTIMATE, not a bill. A seat may be billed
  differently (or not per call at all). Spend can pass a cap, because the cap is checked by the CLI as it goes.
* Caps: `per_call_cap_usd` (default 0.50) is passed to `--max-budget-usd`. `run_cap_usd` (default 5.00) is the sum
  of `total_cost_usd` over this client's calls, including capped and failed calls; the next call after the sum
  reaches the cap raises `SeatRunCapError` before anything is launched. A timeout has no reported cost, so it is
  charged at the per-call cap (pessimistic, on purpose).

Fail closed: a non-zero exit, a timeout, invalid JSON, `is_error` true, a missing or empty `result`, or missing
usage or cost raises. Nothing is ever returned as an empty answer. `subtype == "error_max_budget_usd"` raises the
distinct `SeatBudgetExceededError`.

Auth: the child environment drops CLAUDECODE, every CLAUDE_CODE_* and every ANTHROPIC_* variable, so the seat
login is what runs. A stray ANTHROPIC_API_KEY is otherwise always used by `claude -p` in preference to the seat
login and would bill the key; pass `allow_api_key=True` to keep it on purpose. `--bare` is deliberately NOT used:
bare mode does not read the seat login and needs ANTHROPIC_API_KEY.

No sampling parameters (temperature, top_p, top_k) are accepted: the course never uses them and some current
models reject them (D22). `max_tokens` is accepted for interface compatibility but is NOT enforced: the CLI
reference documents no output-token flag (UNVERIFIED that none exists); the turn, budget and timeout caps bound a call.

Structured output (`json_schema=` on `complete`): adds `--json-schema <compact JSON string>` to the command.
Documented (cli-reference and headless pages, checked 2026-12-11): the flag takes the schema as an inline JSON
string, works in print mode with `--output-format json`, and the parsed object is returned in the `structured_output`
field of the JSON reply; a run that ends without valid structured output has no `structured_output` field.
Confirmed live 2026-12-11 (one call, seat login): it runs with `--max-turns 1` and `--tools ""` and the object parsed.
UNVERIFIED live: whether `result` is empty or holds text when `structured_output` is present, and the error shape on
failure. So the client fails closed: it takes `structured_output` if present, otherwise tries to parse `result` as JSON,
and then checks the object against the schema's top-level `type` ("object") and `required` keys ONLY (no nested or
`properties` checks). Anything else raises `SeatCallError`; an unvalidated string is never returned as structured.
`SeatResult.parsed` is None when no schema was given.

Flag status against https://code.claude.com/docs/en/cli-reference (checked 2026-12-11):
* CONFIRMED in the reference: -p, --output-format json, --max-turns, --max-budget-usd, --permission-mode dontAsk,
  --allowedTools, --tools "" (disables all built-in tools), --system-prompt (replaces the entire default prompt),
  --model, --bare.
* Confirmed live 2026-12-11 (two calls through SeatClient): `--tools ""` and `--system-prompt` together run cleanly with
  the seat login. UNVERIFIED live: that running from an empty temporary directory (so no project CLAUDE.md is
  loaded) changes nothing else; that the JSON keys are stable across Claude Code versions (the field names below
  come from the 2026-12-11 probe, not from a documented schema).
"""
import json
import math
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass


class SeatError(RuntimeError):
    """Base class for every seat-client failure."""


class SeatConfigError(SeatError):
    """Bad arguments, or the `claude` executable cannot be found."""


class SeatCallError(SeatError):
    """The call failed: non-zero exit, timeout, invalid JSON, `is_error`, or a missing or empty result."""


class SeatBudgetExceededError(SeatCallError):
    """The CLI stopped the call at the per-call cap (`subtype` was `error_max_budget_usd`). The cost is counted."""


class SeatRunCapError(SeatError):
    """The sum of total_cost_usd over this client's calls has reached the per-run cap. No call was started."""


@dataclass
class SeatResult:
    """Same first three fields as PP-1's LLMResult, then the rest of what a seat call reports."""
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0
    total_cost_usd: float = 0.0
    stop_reason: str = ""
    model: str = ""
    parsed: object = None      # the validated object when json_schema was given, else None


_SAMPLING = ("temperature", "top_p", "top_k")


def _positive_finite(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise SeatConfigError("%s must be a finite number greater than 0, got %r" % (name, value))
    return float(value)


def _count(name, usage):
    n = usage.get(name)
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise SeatCallError("reply has no valid usage.%s (%r); not treating the call as free" % (name, n))
    return n


_MAX_SCHEMA_CHARS = 20000


def _check_schema(schema):
    """Return (schema dict, compact JSON string). Accepts a dict or a JSON string; top level must be type object."""
    if isinstance(schema, str):
        if not schema.strip() or len(schema) > _MAX_SCHEMA_CHARS:
            raise SeatConfigError("json_schema string must be non-empty and at most %d characters" % _MAX_SCHEMA_CHARS)
        try:
            schema = json.loads(schema)
        except ValueError as e:
            raise SeatConfigError("json_schema is not valid JSON: %s" % e)
    if not isinstance(schema, dict) or not schema:
        raise SeatConfigError("json_schema must be a non-empty JSON object (a dict or a JSON string of one)")
    if schema.get("type") != "object":
        raise SeatConfigError('json_schema must describe an object: top-level "type" must be "object"')
    req = schema.get("required", [])
    if not isinstance(req, list) or not all(isinstance(k, str) for k in req):
        raise SeatConfigError('json_schema "required" must be a list of strings')
    try:
        text = json.dumps(schema, separators=(",", ":"))
    except (TypeError, ValueError) as e:
        raise SeatConfigError("json_schema cannot be encoded as JSON: %s" % e)
    if len(text) > _MAX_SCHEMA_CHARS:
        raise SeatConfigError("json_schema is larger than %d characters" % _MAX_SCHEMA_CHARS)
    return schema, text


def _structured(data, schema):
    """The reply's object, checked against the schema's top-level type and required keys. Raises SeatCallError."""
    if "structured_output" in data:
        obj = data["structured_output"]
    else:
        try:
            obj = json.loads(data.get("result") if isinstance(data.get("result"), str) else "")
        except ValueError:
            raise SeatCallError("a json_schema was given but the reply has no structured_output and its result is not JSON")
    if not isinstance(obj, dict):
        raise SeatCallError("structured reply is not a JSON object")
    missing = [k for k in schema.get("required", []) if k not in obj]
    if missing:
        raise SeatCallError("structured reply is missing required key(s): %s" % ", ".join(missing))
    return obj


def scrub_env(env, allow_api_key=False):
    """Copy of `env` without CLAUDECODE, CLAUDE_CODE_* and ANTHROPIC_* (ANTHROPIC_API_KEY kept only if allowed)."""
    out = {}
    for k, v in env.items():
        if k == "CLAUDECODE" or k.startswith("CLAUDE_CODE_"):
            continue
        if k.startswith("ANTHROPIC_") and not (allow_api_key and k == "ANTHROPIC_API_KEY"):
            continue
        out[k] = v
    return out


class SeatClient:
    """`complete(system, user, max_tokens=700)` through `claude -p`. Construction does no work and needs no login."""

    def __init__(self, model=None, per_call_cap_usd=0.50, run_cap_usd=5.00, timeout_s=120, allow_api_key=False,
                 claude_cmd="claude", env=None):
        self.model = model
        self.per_call_cap_usd = _positive_finite("per_call_cap_usd", per_call_cap_usd)
        self.run_cap_usd = _positive_finite("run_cap_usd", run_cap_usd)
        self.timeout_s = _positive_finite("timeout_s", timeout_s)
        self.allow_api_key = bool(allow_api_key)
        self.claude_cmd = claude_cmd
        self._env = env
        self.spent_usd = 0.0
        self.calls = 0

    def _child_env(self):
        return scrub_env(os.environ if self._env is None else self._env, self.allow_api_key)

    def _argv(self, exe, system, user, cap, schema_text=None):
        # A prompt that starts with "-" could be read as a flag; a leading newline is harmless to the model.
        prompt = "\n" + user if user.lstrip().startswith("-") else user
        argv = [exe, "-p", prompt, "--output-format", "json", "--max-turns", "1", "--permission-mode", "dontAsk",
                "--allowedTools", "", "--tools", "", "--system-prompt", system, "--max-budget-usd", repr(cap)]
        if schema_text:
            argv += ["--json-schema", schema_text]
        if self.model:
            argv += ["--model", self.model]
        return argv

    def complete(self, system, user, max_tokens=700, temperature=None, top_p=None, top_k=None, json_schema=None):
        if temperature is not None or top_p is not None or top_k is not None:
            raise SeatConfigError("sampling parameters (%s) are not supported: the course never sets them" % ", ".join(_SAMPLING))
        if not isinstance(system, str) or not isinstance(user, str) or not user.strip():
            raise SeatConfigError("system and user must be strings and user must not be empty")
        schema, schema_text = _check_schema(json_schema) if json_schema is not None else (None, None)
        if self.spent_usd >= self.run_cap_usd:
            raise SeatRunCapError("seat spend %.4f USD has reached the per-run cap of %.2f USD; no further call is made"
                                  % (self.spent_usd, self.run_cap_usd))
        env = self._child_env()
        exe = shutil.which(self.claude_cmd, path=env.get("PATH"))
        if not exe:
            raise SeatConfigError("the `claude` command was not found on PATH; install Claude Code and log in with your seat")
        self.calls += 1
        with tempfile.TemporaryDirectory() as cwd:   # an empty folder, so no project CLAUDE.md is loaded
            try:
                proc = subprocess.run(self._argv(exe, system, user, self.per_call_cap_usd, schema_text), cwd=cwd, env=env,
                                      stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=self.timeout_s)
            except subprocess.TimeoutExpired:
                self.spent_usd += self.per_call_cap_usd
                raise SeatCallError("claude did not finish within %s s; charged %.2f USD (the per-call cap) as the cost is unknown"
                                    % (self.timeout_s, self.per_call_cap_usd))
            except OSError as e:
                raise SeatConfigError("could not run claude: %s" % e)
        try:
            data = json.loads(proc.stdout)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            data = None
        # Count the cost first, whatever else went wrong.
        cost = data.get("total_cost_usd") if data else None
        if isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost) and cost >= 0:
            self.spent_usd += float(cost)
        if proc.returncode != 0:
            tail = (proc.stderr or "").strip()[-300:]
            raise SeatCallError("claude exited with status %d. %s" % (proc.returncode, tail))
        if data is None:
            raise SeatCallError("claude printed output that is not a JSON object")
        if data.get("subtype") == "error_max_budget_usd":
            raise SeatBudgetExceededError("the call hit its per-call cap of %.2f USD and returned no answer (cost counted: %s)"
                                          % (self.per_call_cap_usd, cost))
        if data.get("is_error"):
            raise SeatCallError("claude reported an error: %s" % str(data.get("result") or data.get("subtype"))[:300])
        parsed = _structured(data, schema) if schema is not None else None
        text = data.get("result")
        if schema is not None and not (isinstance(text, str) and text.strip()):
            text = json.dumps(parsed)      # result may be empty when structured_output carries the answer (UNVERIFIED)
        if not isinstance(text, str) or not text.strip():
            raise SeatCallError("claude returned no result text (subtype %r)" % data.get("subtype"))
        if not isinstance(cost, (int, float)) or isinstance(cost, bool) or not math.isfinite(cost) or cost < 0:
            raise SeatCallError("reply has no valid total_cost_usd (%r); the run cap cannot be enforced" % (cost,))
        usage = data.get("usage")
        if not isinstance(usage, dict):
            raise SeatCallError("reply has no usage; not treating the call as free")
        mu = data.get("modelUsage")
        model = ""
        if isinstance(mu, dict) and mu:
            def _c(k):
                v = mu[k].get("costUSD") if isinstance(mu[k], dict) else None
                return v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0
            model = max(sorted(mu), key=_c)
        stop = data.get("stop_reason")
        return SeatResult(
            text, _count("input_tokens", usage), _count("output_tokens", usage),
            _count("cache_creation_input_tokens", usage), _count("cache_read_input_tokens", usage),
            float(cost), stop if isinstance(stop, str) else "", model or (self.model or ""), parsed)
