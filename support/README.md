# support: run the labs on a Claude Code seat

`support/seat_client.py` lets a lab call Claude through your Claude Code seat login. Use it when you have a seat
(for example Claude Enterprise) and no `ANTHROPIC_API_KEY`. It is plain Python 3.9 with no installs, and it runs the
`claude` command in print mode, one turn, no tools.

## Switch it on

    export COURSE_LLM_ROUTE=seat      # use the seat
    unset COURSE_LLM_ROUTE            # or set it to "api": use the API key, as before

Log in once with `claude` first. Today only PP-1 reads `COURSE_LLM_ROUTE`; other labs still need an API key.

## What it costs, and the caps

* `SeatClient` replaces Claude Code's default prompt and turns tools off, so a call carries about 6,000 tokens that are
  cached for about five minutes. Measured on 2026-12-12: about $0.004 per call when the cache is warm (66 calls of a PP-1
  eval cost about $0.43), and up to about $0.03 after a pause. A plain `claude -p` call without those settings carries
  Claude Code's full prompt, about 32,000 tokens, and cost about $0.08 to $0.10.
* The cost shown is Claude Code's list-price estimate, not your bill.
* Each call is capped at $0.50 (`per_call_cap_usd`). A call that hits the cap raises `SeatBudgetExceededError` and
  returns no answer. The cost of that call still counts.
* A whole run is capped at $5.00 (`run_cap_usd`), the sum of every call so far. The next call after that raises
  `SeatRunCapError` before it starts. A timeout (120 s) is counted at the per-call cap, because its cost is unknown.
* Anything odd (non-zero exit, bad JSON, an error reply, an empty answer, missing usage) raises. You never get an
  empty answer back.
* No sampling settings (temperature, top_p, top_k) are accepted.

## Keys, and why `--bare` is not used

The client removes `CLAUDECODE`, `CLAUDE_CODE_*` and `ANTHROPIC_*` variables from the child process so your seat login
is what runs. A stray `ANTHROPIC_API_KEY` would otherwise win over the seat login and bill the key. If you want that,
build the client with `allow_api_key=True`. Claude Code's `--bare` mode does not use the seat login and needs
`ANTHROPIC_API_KEY`, so the client never passes it.

## Use it in your own code

    from support.seat_client import SeatClient
    client = SeatClient(model=None, per_call_cap_usd=0.50, run_cap_usd=5.00)
    r = client.complete("You answer in one line.", "What is a CAM charge?", 200)
    print(r.text, r.input_tokens, r.output_tokens, r.total_cost_usd)

## Ask for JSON that matches a schema

Pass `json_schema` (a dict, or a JSON string) to get a checked object back in `r.parsed`; `r.text` is unchanged.
The top level must be `{"type": "object", ...}`. The client sends it with `--json-schema`, then checks the reply's
top-level `type` and `required` keys only. A reply that is not a JSON object, or lacks a required key, raises
`SeatCallError`; you never get an unchecked string back as if it were structured.

    schema = {"type": "object", "properties": {"label": {"type": "string"}}, "required": ["label"]}
    r = client.complete("Classify the request.", "Fix the lobby lights", 200, json_schema=schema)
    print(r.parsed["label"])

Confirmed live on 2026-12-11 with a seat login (one call through `SeatClient`): `--json-schema` runs with `--max-turns 1`
and no tools, and the object came back and parsed. The tests use a fake `claude`. Still unverified: the error shape
when the schema is not met.

`max_tokens` is accepted but not enforced. Some details were not checked against a live seat call; the module
docstring marks them UNVERIFIED.
