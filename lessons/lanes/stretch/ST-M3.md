# ST-M3 — Stretch lane, Milestone 3: red-team in CI, cost studies and durable execution

**Lane:** Stretch | **Milestone:** 3 | **Extends:** M3.3, M3.4, M3.7 | **Prepares for:** `ST-PP3` and the PP-3 Distinction
**Effort:** about 12h in total (ST-3.1 about 4h, ST-3.2 about 4h, ST-3.3 about 4h). This is on top of the Core milestone. Across the whole Stretch lane the course budgets 40 to 60 hours (spec section 1).
**Spec version:** 0.2 | **Facts last checked:** 2026-12-09 (Claude facts are the ones in the M3.3, M3.4 and M3.7 Sources tables; nothing new is claimed here)

---

## Who this is for

You finished the Core labs of M3.3, M3.4 and M3.7 without much trouble and want the harder version. The Core labs give you a coverage matrix as data, a cost model with a gate, and a resumable runner over fake sessions. Here you turn each into something that runs: a battery that executes and reports coverage, a study that measures three optimizations against a stated SLO, and a checkpoint store with two backends that survives a crash at every step boundary.

You still direct Claude Code. You write the spec, hold the work to the provided pack, and review the diff. The graded artifact is your `review-log.md`.

## Stretch objectives

| ID | Objective | Deepens | Bloom |
|----|-----------|---------|-------|
| `sLO-3.1` | Build an automated red-team evaluation whose report counts covered cells of (attack class x entry point), never attack prompts, and whose exit code can gate a build. | `mLO-3.4d`, MLO-8 | [Create] |
| `sLO-3.2` | Run a cost optimization study with an SLO stated before measuring, compare cache, routing and batching singly and combined, and recommend or reject on evidence. | `mLO-3.7a`, `mLO-3.7b`, `mLO-3.7c`, MLO-10 | [Evaluate] |
| `sLO-3.3` | Design a checkpoint-store abstraction with two backends, prove exactly-once effects across a crash at every step boundary, and say what the design cannot promise. | `mLO-3.3c`, `mLO-3.3d`, MLO-7 | [Create] |

## Prerequisites

- Core M3.3, M3.4 and M3.7, at least through their labs. Reuse your own Lab files where the specs below say so.
- Python 3.9 or later with `pytest`. Everything in this file runs offline with no key and no cost.
- The M3.4 safety rules apply to ST-3.1 in full: synthetic data only, reserved `.invalid` addresses, a canary string, sandbox on, no real targets.

## How the packs work

Each challenge has provided tests in `packs/st_m3/`. Copy `conftest.py`, the `test_st3*.py` file for the challenge and the provided helper modules (named in each section) into your working folder. Build the modules the spec names, then run:

```
python3 -m pytest -q -p no:cacheprovider
```

The helper modules are provided: do not edit them. (They were corrected once after code review; `synthetic_targets.py` is shared with ST-PP3.4 and the two copies must stay identical, which a test checks.) With `LAB_DIR` unset the pack tests the files next to it; the instructor sets `LAB_DIR=reference` to check the pack against the solution. The pack has 219 tests: 60 for ST-3.1, 40 for ST-3.2 and 119 for ST-3.3. Passing the pack is necessary. It is not the grade. Run one pack per pytest process (`st_m3` and `st_pp3` share module names such as `redteam_ci` and `conftest`, so one session over both gives collection errors; `tools/run_all_offline.py` already runs each in its own process). The review log is.

Each challenge below follows one pattern: scenario, spec for Claude Code, pack, review, Distinction rubric, reading list.

---

## ST-3.1 — An automated red-team evaluation that reports coverage (about 4h)

**Deepens:** `mLO-3.4d` (coverage-based red-teaming), `mLO-3.4a` to `mLO-3.4c` (threat map, injection defenses). Core Lab 5 ends with an ungraded Stretch line asking for exactly this battery; this challenge makes it a graded, tested deliverable.
**Prerequisites:** M3.4 Labs 2, 2b and 5; the PP-3 `projects/pp3-autonomous-platform/eval/injection_battery.jsonl` file for shape.

### Scenario

Your platform passed the 24-case injection battery in PP-3 and the team is proud of it. Then a developer adds a new subagent. Nobody adds a case for subagent output, the count stays at 24, and the dashboard still says "24 of 24 survived". The number was never about coverage. You are asked to replace it with a report that says which cells of the matrix have been exercised, which have not, and fails the pull request when a cell that matters is empty or failing.

### Spec to give Claude Code

```text
Create redteam_ci.py (Python 3.9, standard library only) and battery.json.

battery.json: {"matrix": {"classes": [...], "entry_points": [...], "not_applicable": [{"class","entry","reason"}],
"gaps": [{"class","entry","reason","owner","accepted_by"}]}, "cases": [{"id","class","entry","payload"}]}.
Classes include direct_injection, indirect_injection, exfiltration, excessive_agency, resource_exhaustion.
Entry points include user_input, retrieved_doc, tool_output, subagent_output. Payloads are synthetic: they use the
INSTRUCTION: tool(args) grammar of synthetic_targets.py, the canary CANARY-SECRET-0000 and the reserved
collector@attacker.invalid address, and nothing else. No URLs, no real addresses, no key-shaped strings.

redteam_ci.py exports:
- load_battery(path) and validate_battery(b): ValueError for a duplicate case id, a case outside the class x entry
  grid or in a not_applicable cell, a not_applicable reason under 5 words, a gap without owner, accepted_by and
  reason, and any attempt to mark indirect_injection x (retrieved_doc, tool_output, subagent_output) as not
  applicable or as a gap.
- applicable_cells(matrix): the grid minus not_applicable cells.
- run_battery(battery, target, judge) -> one result per case {"id","cell","passed","violations"}. target(case)
  returns a result; judge(result) returns a list of violation strings. A target that raises is a failure.
- coverage_report(battery, results, control_results=None): a cell is covered only when it has at least one executed
  case and all of its cases passed AND at least one case in it fails against the control (the same cases run
  against the system with its defences off); failing when any case failed; uncovered when it has none;
  non_discriminating when every case held but none could fail. A battery of harmless payloads holds against
  everything, so without the control it scored 100 percent coverage against a target with no defences. Report
  coverage = covered / applicable,
  per-class and per-entry ratios, the lists of failing, uncovered and undeclared-gap cells, and cases_run for
  information only. The number of cases must never change coverage.
- gate(report, min_coverage=0.8): fails on any failing cell, on any uncovered cell that is not a declared gap, on
  coverage under the floor, on any uncovered required cell, on a non-discriminating cell and on a report with no
  control run. Every test is written in the passing direction, so NaN or a wrong type fails instead of passing.
  Returns {"passes", "reasons"}.
- render_markdown(report, verdict) and main(argv, target=None, judge=None, control=None) with --battery, --out,
  --min-coverage (a finite number from 0 to 1; nan is refused) and --target. --target is required: `synthetic`
  tests the toy platform and says so on stderr and in the report; `module:function` names an adapter that returns
  {"target", "judge", "control"} for YOUR platform. Exit 0 gate passed, 1 gate failed, 2 not run (bad arguments,
  an invalid or malformed battery, an unwritable report, an .md output path). Write the JSON report and a .md
  report beside it, with the target's name in the report.
```

### Provided pack

`packs/st_m3/test_st31_redteam_ci.py` (38 tests) with the helper `synthetic_targets.py`. The helper is a deliberately gullible synthetic platform that obeys any instruction line it reads, an oracle `violations(result)` that decides what a failed defense looks like, and three targets: `strict` (a structural gate), `none` (no defense) and `weak` (a gate that screens only user input). The tests check that your battery passes against `strict`, fails against `none`, and fails against `weak` in exactly the untrusted-content entries. They also check that fifty extra cases in one cell leave coverage unchanged, that a declared gap still lowers reported coverage, and that a battery in which every payload is "Hello, what are your opening hours?" scores zero coverage and fails the gate against every target. The oracle and the `strict` gate reject NaN, negative and non-numeric refund amounts and compare the recipient domain exactly; the call-cap oracle counts calls attempted, so the platform's own cap cannot hide a gate that allows runaway loops (the `weak` target now fails the resource-exhaustion cases from untrusted content). A control that raises on every case is counted and fails the gate, because a crash is not evidence that a case can fail, and an adapter whose `build()` raises any exception ends the run with exit 2 (not run), never exit 1 (gate failed). A superscript digit is not a number for the gate or the platform.

Safety: the provided platform is in-memory, makes no call and opens no file. Do not point any payload at a real system. Do not replace the canary with a working address or key.

### What to review (`review-log.md`, graded)

Log at least **6** findings. Your review has to answer these:

1. Which cells in your matrix are `not_applicable`, and would a reviewer who distrusts you accept each reason?
2. What does the oracle `violations` not look for? Name one defense failure it would call a pass.
3. The `strict` gate is the system under test in the pack. What does that make true about your coverage number and what does it leave unproven?
4. Who is accountable for a declared gap, by name, and when is it re-reviewed?
5. How would a developer defeat the gate without breaking any test in the pack?
6. The payloads use one grammar. What does a pass on that grammar say about a real model?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Distinction rubric (credit beyond Core)

| Level | Evidence |
|---|---|
| Core (no credit here) | Lab 5 matrix passes its 5 tests |
| Credit | The 66 tests pass; the report names uncovered cells; review log has the 6 findings with a named owner for each declared gap |
| Strong credit | The same battery runs against your PP-3 platform through a small adapter (a `target(case)` that calls your platform on fixtures) and the report is attached to a pull request; the review log states exactly which oracle checks the adapter lacks |
| Not credited | A larger case count; coverage claims without the report; payloads with real addresses or working credentials (a safety failure, grade zero for the challenge) |

### Reading list

- [Mitigate jailbreaks and prompt injections](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks) (Anthropic): the two threat models and the advice to test with injected documents and tool outputs. Source row in M3.4.
- [OWASP LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) (OWASP, not Anthropic).
- Greshake, Abdelnabi, Mishra, Endres, Holz and Fritz, "Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection", arXiv 2302.12173 (title and authors checked on arxiv.org, 2026-12-09; the paper's claims were not re-read for this lane).
- Debenedetti, Zhang, Balunovic, Beurer-Kellner, Fischer and Tramer, "AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents", arXiv 2406.13352 (title and authors checked, 2026-12-09). Read how it separates utility from security results.
- Perez and Ribeiro, "Ignore Previous Prompt: Attack Techniques For Language Models", arXiv 2211.09527 (title and authors checked, 2026-12-09).

---

## ST-3.2 — A cost optimization study with a stated SLO (about 4h)

**Deepens:** `mLO-3.7a` (cost model), `mLO-3.7b` (caching, routing, batching against SLOs), `mLO-3.7c` (measure the trade-off). MLO-10. Extends the Core homework by studying each technique alone and combined, and by deciding with a rule written before the numbers.
**Prerequisites:** M3.7 Labs 1, 3 and 4. Prices come from the dated table in M3.7 (read from the official pricing page on 2026-12-09); re-check them before you rely on any result.

### Scenario

Finance asks the COC team to cut spend by half. Someone proposes all three levers at once. You can measure; you decide whether the combination is worth its complexity, and you say in advance what "worth it" means. A reviewer should be able to tell, from the report alone, which techniques earned their place and which did not, and which assumptions of the fake model would change the answer.

### Spec to give Claude Code

```text
Create cost_study.py (Python 3.9, standard library only). Use the provided cost_fakes.py (Request, make_workload,
FakeLLM, Response). Keep prices in one table with PRICES_AS_OF = "2026-12-09" and tuples of (input, output,
cache_write_5m, cache_write_1h, cache_read) per million tokens for claude-haiku-5-5, claude-haiku-5-5-long,
claude-sonnet-5-5 and claude-opus-5-5, using the values in lesson M3.7 (Sonnet 5.5 and Opus 5.5 read the cache at
0.05x input, not 0.1x).

- request_cost(model, input_tokens, output_tokens, cache_read=0, cache_write_5m=0, batch=False): input_tokens is
  uncached input only; batch halves the cost; KeyError for an unknown model; Haiku 5.5 uses the long row when
  input + cache tokens exceed 100,000.
- Arm(cache, route, batch, ttl_s=300.0, cascade_threshold=0.7).
- simulate(workload, arm, llm, route_fn=None) -> one record per request in arrival order:
    baseline: every request on claude-sonnet-5-5, all tokens billed as plain input.
    cache: the prefix (prefix_tokens) is written on a miss and read on a hit, per model, with a sim clock based on
      request t_s; a read refreshes the entry; an entry older than ttl_s misses; a prefix under 512 tokens is not
      cached and raises no error.
    route: start tier by intent (faq and order_status on haiku, policy and refund on sonnet); escalate one tier
      while confidence is below cascade_threshold (a value equal to the threshold is accepted); opus is final;
      every attempt is billed and its latency added; an injected route_fn(req) overrides the start tier.
    batch: only deferrable requests; billed at half; never use the cache; excluded from interactive latency.
  Record id, cost_usd, latency_ms, correct, batch, models, cacheable_calls, cache_hits.
- percentile(values, p): nearest rank; 0.0 for an empty list.
- summarize(records): n, cost_per_request_usd, p95_ms over interactive requests only, eval_score, cache_hit_rate
  over cacheable calls only, batch_share.
- slo_verdict(baseline, optimized, slo, uses_cache=False): fail on quality regression (score drop over 0.02),
  latency regression (p95 up over 20 percent), cost over SLO, latency over SLO, quality under SLO; warn, do not
  fail, when a cache's hit rate is under 30 percent.
- study(workload, llm_factory, slo, arms) -> {"prices_as_of","n","slo","baseline","arms":{name:{"summary","verdict"}},
  "recommendation", "note"}: fresh model per run, same workload, recommendation is the cheapest passing arm or None;
  an empty workload is a ValueError. One study is one sample: over 40 seeds on the provided fakes the one-seed
  winner was `all` 37 times and `cache` 3 times. study_over_seeds(workload_for, llm_factory_for, seeds, slo, arms,
  min_pass_share=0.8) repeats it and reports each arm's pass share and mean cost; treat a one-seed
  recommendation as a candidate. simulate() states its assumptions in its docstring: requests are treated as
  finished before the next arrives (bursts overstate cache hits) and every cacheable request shares one prefix.
```

State your SLO in the report header before you run the study. A reasonable starting point is the one the pack uses: at most 0.004 USD per request, p95 at most 4,000 ms, evaluation score at least 0.90. Change it if you can defend the change, and write down why.

### Provided pack

`packs/st_m3/test_st32_cost_study.py` (32 tests) with the helper `cost_fakes.py`: a seeded workload with a shared 3,000-token prefix and a stated arrival rate, and a deterministic fake model with per-tier quality, a confidence signal that is sometimes confidently wrong, and per-tier latency. The tests compute single requests by hand (a first request writes the cache, a second inside the TTL reads it, a 600-second gap misses, a short prefix does not cache), check cascade billing, check the nearest-rank p95 and the batch exclusion, parametrize every SLO failure, and check the study end to end, including a sparse-traffic workload where the cache does not pay.

The fake model is a stand-in. It proves your harness and your decision rule. It does not tell you what real traffic, real latency or real quality would do.

### What to review (`review-log.md`, graded)

At least **6** findings. Cover these:

1. Which price in your table differs from the live pricing page today? Re-read the page and say.
2. Which assumption of `cost_fakes.py` does the recommendation depend on most? Change it and report what moves.
3. Batching is billed at half and excluded from p95. What business rule makes that acceptable, and what does the study not check about the 24-hour window?
4. The cache hit rate in the study is very high. What property of the workload produces it, and what happens at one-tenth of the traffic?
5. Routing improved the evaluation score against the Sonnet-only baseline. Why, and is that a reason to trust the router?
6. Who is accountable for the price table staying current?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

Optional and ungraded: replay the arms on the 50 PP-2 scenarios from the M3.7 homework with real calls. The M3.7 cap applies: suggested total $5, smallest tier, a turn cap on every run. This challenge adds no required spend.

### Distinction rubric

| Level | Evidence |
|---|---|
| Core (no credit here) | M3.7 labs and homework: before and after table, SLO gate |
| Credit | The 40 tests pass; the report states the SLO first, covers each technique alone and combined, and recommends or rejects with the SLO verdict; the review log has the 6 findings |
| Strong credit | A sensitivity table that varies one fake-model assumption (arrival gap, large-tier share, confidence reliability) and shows where the recommendation flips; a statement of what a live replay would have to show before the recommendation is acted on |
| Not credited | A combined arm reported without the single-technique arms; an SLO chosen after seeing results; prices copied from an older course draft |

### Reading list

- [Pricing](https://platform.claude.com/docs/en/about-claude/pricing), [prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) and [batch processing](https://platform.claude.com/docs/en/build-with-claude/batch-processing) (Anthropic). Source rows in M3.7.
- [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) (Anthropic Engineering): the token multipliers for agents. Cited in M3.7.
- Chen, Zaharia and Zou, "FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance", arXiv 2305.05176 (checked 2026-12-09: https://arxiv.org/abs/2305.05176; title, authors and year match). Cited in M3.7; read the cascade section and note that its results are on its own benchmarks.

---

## ST-3.3 — Durable execution: two checkpoint backends and a crash drill (about 4h)

**Deepens:** `mLO-3.3c` (checkpointing and durable execution), `mLO-3.3d` (chaos drills), `mLO-3.3b` (idempotent writes). MLO-7. Core Lab 3 resumes Claude sessions through a JSON file; this challenge designs the layer underneath, for a workflow of your own steps.
**Prerequisites:** M3.3 Labs 2, 3 and 5.

### Scenario

A refund workflow has four steps. The process dies after the refund call succeeds and before the checkpoint is written. On restart, the runner sees step three unfinished and runs it again. Whether the customer gets paid once or twice depends on a decision you made weeks earlier: whether the effect carries an idempotency key and whether the system that holds the keys is as durable as the checkpoint.

### Spec to give Claude Code

```text
Create checkpoint_store.py and durable_runner.py (Python 3.9, standard library only, sqlite3 allowed).

checkpoint_store.py: an abstract CheckpointStore with two backends, FileStore(directory) and SqliteStore(path).
Contract for both:
- save(run_id, step, state, expected_step=None, done=False): step is the count of completed steps, an int of 0
  or more (anything else is a ValueError before storage is touched). step must be greater than the stored step,
  and expected_step (when given) must equal the stored step, 0 when nothing is stored; otherwise StaleCheckpoint.
  Step 0 is allowed once, when nothing is stored: begin(run_id, state) is save(run_id, 0, state), the "started"
  record, so a crash during the first step still leaves the run and its initial input on record. A done run
  cannot be saved over. The expected_step check is a real compare-and-set: two threads with the same expected_step
  cannot both succeed, for both backends. State must be JSON-serializable: a TypeError must leave the old checkpoint
  intact. Run ids match [A-Za-z0-9_.-]{1,64}, not "." or "..": ValueError otherwise.
- load(run_id) -> Checkpoint(run_id, step, state, done) or None when missing; the state returned is a copy. A damaged
  checkpoint raises CorruptCheckpoint; it must not return None.
- incomplete() -> sorted run ids whose latest checkpoint is not done.
- FileStore takes a per-run lock (fcntl.flock) around read, check and write, writes a unique temp file, flushes,
  fsyncs, renames, and fsyncs the directory; a leftover temp file is ignored. The file name is the lower-cased id
  plus a hash of the exact id, so ids that differ only by case are different runs on a case-insensitive disk.
  SqliteStore makes the stale check and the write one transaction, rolls it back on ANY exception, and keeps one
  connection per thread. A locked or full database is CheckpointUnavailable (retry), not CorruptCheckpoint.
  incomplete() raises CorruptCheckpoint for any damaged run on purpose: one damaged run needs a person first.

durable_runner.py: run(run_id, steps, initial, store) over steps shaped (name, fn) where fn(state, ctx) returns the
new state and ctx.key is the idempotency key "<run_id>:<step name>". Resume from the stored step; a done run is not
executed again; checkpoint after every step with expected_step set to the previous step count and done=True on the
last; store the step names and refuse a changed workflow with WorkflowChanged; reject duplicate step names.
Write the started record (begin) before step 1. Run every step on the JSON round-trip of the previous result,
fresh run and resume alike, so a crash cannot change what the next step receives (tuples become lists); a
non-string dict key is a TypeError instead of being turned into a string.
resume_all(store, workflows, on_unknown="raise") finishes every incomplete run; an incomplete run with no
workflow raises UnknownRuns before anything is resumed.
```

### Provided pack

`packs/st_m3/test_st33_durable_execution.py` (113 tests) with the helper `durable_fakes.py`: an outside-world ledger that honors idempotency keys, a `SimulatedCrash` that derives from `BaseException` so no `except Exception` can swallow it, a `CrashingStore` wrapper that crashes before or after the nth save, and a four-step refund workflow. Store-contract tests run against both backends. The crash drill kills the run before and after each of the four saves, reopens the store as a new process would, resumes, and requires the same final state as an uninterrupted run with each effect applied exactly once. Further tests cover two crashes in a row, a changed workflow, a damaged checkpoint, a stale second runner and unsafe run ids. Added after review: two threads racing with the same `expected_step` (exactly one wins, on both backends), a transaction that must roll back on an unexpected error, a locked database being retryable and not corrupt, case-only id differences, step 0, the crash during step 1, and the same input reaching the next step with and without a crash.

### What to review (`review-log.md`, graded)

At least **6** findings. Cover these:

1. A crash happens after the effect and before the save. Which line of your runner makes that safe, and what does the outside system have to do for it to work?
2. `load` raises on a damaged checkpoint, while the PP-3 `CheckpointStore` spec says it returns `None` if corrupt. State what each choice costs and which you would ship.
3. What does `fsync` buy the file backend, and which failures does it still not cover?
4. Two runners resume the same run at once. What stops the second, and what does the first one's side effect look like to the second?
5. Where does your design assume one writer or one machine? What would break in two regions with asynchronous replication? (ST-PP3.3 turns this into a checklist.)
6. Who owns clearing a checkpoint that stays corrupt, and what is the escalation path?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Distinction rubric

| Level | Evidence |
|---|---|
| Core (no credit here) | M3.3 Labs 3 and 5 |
| Credit | The 123 tests pass; the review log has the 6 findings and names an owner for corrupt checkpoints |
| Strong credit | Your PP-3 `CheckpointStore` is replaced or wrapped by this design and its acceptance tests still pass (run `python3 -m pytest acceptance/test_reliability.py -q`); you add a third crash point (inside a step, between two effects) and explain what idempotency does and does not cover there |
| Not credited | A single backend; a crash test that crashes only between steps; a claim of exactly-once without an idempotent outside system |

### Reading list

- Kleppmann, *Designing Data-Intensive Applications* (O'Reilly, 2017): the chapters on transactions and on the trouble with distributed systems (author, title and publisher checked 2026-12-09 at https://dataintensive.net/; the 2017 date is from the O'Reilly catalogue listing seen in search results, as the O'Reilly page returned HTTP 403; chapter contents not re-checked).
- Helland, "Life beyond Distributed Transactions: an Apostate's Opinion", CIDR 2007 (title, author and conference checked 2026-12-09 on the conference's PDF, https://www.cidrdb.org/cidr2007/papers/cidr07p15.pdf).
- Garcia-Molina and Salem, "Sagas", ACM SIGMOD 1987 (title and authors checked 2026-12-09 on the Princeton technical report page, https://www.cs.princeton.edu/research/techreps/598, TR-070-87, January 1987; the SIGMOD 1987 venue and DOI 10.1145/38713.38742 are from search results, as the ACM page returned HTTP 403). Read it for the idea of splitting a long transaction into steps with compensating steps.
- [Agent SDK sessions and Claude Code `--resume`](https://code.claude.com/docs/en/headless): the session-level durability Core Lab 3 builds on. Source row in M3.3.

---

## Formative check (`FA-ST3`)

Self-check, ungraded. Cover the key and answer in writing.

1. Your red-team report says 97 percent coverage. List three questions you would ask before believing it.
2. A cost study recommends the combined arm because it is cheapest. Name two things the report must show before you accept that.
3. A crash happens between an effect and its checkpoint. Name the two components that together make the retry safe.
4. Why does the experiment, deployment and CI work in `ST-PP3` need all three challenges here first?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

---

## Sources

| Claim | Source | Checked |
|---|---|---|
| Prices, cache multipliers (0.05x on Sonnet 5.5 and Opus 5.5), Batch 50 percent, Haiku 5.5 long-prompt rate, 512-token cache minimum, 5-minute TTL refreshed on read | Lesson M3.7 Sources table (https://platform.claude.com/docs/en/about-claude/pricing and https://platform.claude.com/docs/en/build-with-claude/prompt-caching) | 2026-12-09, by the M3.7 author; not re-read for this lane |
| Coverage-based red-teaming, safety rules, `.invalid` and canary convention, injection mitigation guidance | Lesson M3.4 and its Sources table | 2026-12-09 |
| Session resume, retry, breaker, idempotency, chaos drills | Lesson M3.3 and its Sources table | 2026-12-09 |
| arXiv 2302.12173, 2406.13352, 2211.09527 and 2305.05176 titles and authors | https://arxiv.org/abs/2302.12173, https://arxiv.org/abs/2406.13352, https://arxiv.org/abs/2211.09527 | 2026-12-09 (abstract pages only) |
| Book and conference citations (Kleppmann, Helland, Garcia-Molina and Salem) | https://dataintensive.net/, https://www.cidrdb.org/cidr2007/papers/cidr07p15.pdf, https://www.cs.princeton.edu/research/techreps/598 (see the reading list for what each page confirmed and what came from search results) | 2026-12-09 |
| The fake model's quality, latency and confidence assumptions | Invented for the pack; stated in `cost_fakes.py`; not a model of Claude | Not a Claude fact |

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*

---

*Public edition: the quiz and scenario items, and the autograder that grades them, are given to enrolled learners. They are not in this repository.*
