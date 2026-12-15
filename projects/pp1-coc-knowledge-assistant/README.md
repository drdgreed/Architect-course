# PP-1: The COC Knowledge Assistant

Production Project 1, the Milestone 1 gate. You direct Claude Code to build and deploy a grounded RAG assistant, and you prove it with a provided acceptance-test pack, an eval gate and a container. You review the code it writes. You do not write it yourself.

Industry shape: Intercom Fin, Glean Assistant, Notion Q&A. Grounded answers over a permissioned corpus.

## What you build

An assistant for a fictional smart-home retailer, Lumina, that:

1. ingests a mixed-format knowledge base (64 synthetic documents in `data/corpus/`, described in `data/CORPUS.md`);
2. retrieves with BM25 plus dense search, fused and re-ranked;
3. answers with citations on every answer, in a validated structure (answer, citations, confidence);
4. refuses when nothing relevant is found (a small deterministic gate, honest about what it cannot catch), and escalates to a person when it cannot give a reliable sourced answer;
5. prefers newer documents when policies conflict, and ignores instructions hidden in documents;
6. is scored by a RAGAS-style gate that fails the build under a faithfulness threshold;
7. runs in a container behind FastAPI with a one-page UI.

## Requirements and objectives

| Requirement | Maps to | Acceptance tests |
|---|---|---|
| Ingest pipeline (chunk, embed, store) over a multi-format corpus | mLO-1.3b | `test_ingest.py` |
| Hybrid retrieval with re-ranking; citations on every answer | mLO-1.4a, mLO-1.3b | `test_retrieval.py`, `test_answering.py` |
| Refuses or escalates when context is insufficient | mLO-1.4b | `test_answering.py` |
| Eval suite with a 30-plus item golden set; build fails under the faithfulness threshold | mLO-1.4c, MLO-5 (seed) | `test_evalgate.py` |
| Structured, validated answers | mLO-1.1d | `test_answering.py` |
| Container (Dockerfile and compose) behind FastAPI with a minimal UI; secrets from the environment; README | MLO-1, MLO-14 (gap G1) | `test_gateway.py`, `test_deploy_files.py` |
| Acceptance pack passes; spec, `CLAUDE.md`, plan-mode transcript and review log submitted | MLO-13, mLO-0.2b, mLO-0.2d | the whole pack, plus your submission |
| ADR documenting trade-offs | MLO-12 | `templates/adr.md` |

## What is in this folder

| Path | Purpose |
|---|---|
| `SPEC.md` | The specification you give Claude Code. |
| `CLAUDE.md.template` | Starter project `CLAUDE.md`. Copy to `CLAUDE.md`. |
| `.claude/settings.json.template` | Starter permission rules. Copy to `.claude/settings.json`. |
| `acceptance/` | The offline pytest pack (190 tests, one of them a strict expected failure that the refusal-gate section explains; see `acceptance/README.md`). Do not edit it. |
| `data/corpus/`, `data/CORPUS.md` | The knowledge base and its guide. Do not edit. |
| `eval/golden.jsonl` | The golden set (56 items). Do not edit. |
| `eval/split.json`, `eval/split.py` | The development (37) and held-out (19) split of the golden set, and the rule that makes it. Tune on development; report held-out. |
| `Dockerfile`, `compose.yaml`, `.dockerignore`, `.env.example` | Deploy files. Review them; adapt them if your build differs. |
| `templates/review-log.md`, `templates/adr.md` | Starting points for the graded review log and ADR. Copy them to `review-log.md` and `adr.md` at your project root. |
| `Makefile`, `requirements.txt`, `requirements-dev.txt`, `pytest.ini` | Make targets, runtime dependencies, test dependencies (adds `httpx` for the FastAPI test) and pytest settings. |
| `data/*.md`, `data/check_corpus.py` | Six short original policy files and the corpus checker. See `data/CORPUS.md`. |
| `reference/` | Instructor solution. Do not open it before you submit. Keep it private when this repo is hosted. |

## How to work

1. Copy the project folder to your own repo, without `reference/`. Copy `CLAUDE.md.template` to `CLAUDE.md` and `.claude/settings.json.template` to `.claude/settings.json`. Copy `templates/review-log.md` to `review-log.md` and `templates/adr.md` to `adr.md` at the project root. Every default in this folder (Dockerfile, `compose.yaml`, Makefile) builds your own `coc_assistant/`, so your copy builds without `reference/`.
2. Start Claude Code in plan mode. Give it `SPEC.md` and ask for a plan. Read the plan, change it where you disagree, and save the transcript.
3. Approve the plan and have Claude Code build one module at a time. After each module, run its tests.
4. Read every diff. You write `review-log.md` yourself, not Claude Code: log at least three review findings, with evidence. The log is graded on what you caught by reading, so the settings template denies `Edit(review-log.md)`.
5. Run the eval gate against the golden set, record the scores, and write `adr.md`. Claude Code may draft the ADR (the settings template allows `Edit(adr.md)`), but treat the draft as a first pass you must revise, because the ADR is graded as your own reasoning.
6. Build the container and answer one question through it. On the seat-only track (a Claude Code seat and no API key), the container check is the image build, `/health` answering, and `test_gateway.py`, which drives `/ask` with a fake client, because the image has no Claude Code login. A live container answer needs an API key and is optional.

**Permission mode.** The settings template starts in plan mode. Read the plan, then switch to `acceptEdits` yourself. The template allows edits to `coc_assistant/**` and a few docs, asks before it edits `Makefile`, `Dockerfile`, `compose.yaml` or `.dockerignore` or runs `make`, and denies reads of secret files, `WebFetch` and the usual dangerous commands. The deny list matches command spellings, so it is a guardrail and not a boundary. The sandbox setting is the boundary: the template turns it on and does not let a blocked command fall back to running unsandboxed. Do not use `bypassPermissions` unless Claude Code runs inside a container or VM with no access to your keys and files.

## Run the acceptance tests

No network, no API key, no FastAPI needed. `make eval` and `make run` do need the runtime packages: `pip install -r requirements.txt`. Python 3.9 or later and `pytest`.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt   # pytest and httpx; the acceptance pack itself needs only pytest
# your build, with coc_assistant/ in the project root:
python3 -m pytest acceptance
# or point at any folder that contains coc_assistant/:
LAB_DIR=/path/to/your/project python3 -m pytest acceptance
```

Without `LAB_DIR`, the pack uses `./coc_assistant` if it exists, otherwise `reference/`. If FastAPI is installed, one extra test exercises the web shell with its test client. If it is not, that test checks the guarded import instead. Unit tests use a scripted fake model, so no test spends money. The pack covers wrong-implementation cases on purpose: a refusal gate that depends on the model or that over-refuses (`test_refusal_gate.py` runs the 56 golden items as a train and a held-out half, plus 20 fresh questions, offline), a retriever that has lost its keyword or its dense stage (`test_retrieval.py` takes one stage away with a blind or a concept-only embedder), invented figures, citations to chunks the model was never shown, repair that must stop at the turn cap, a refusal gate that must not call the model, spend caps, and bad golden rows.

## Cost and spend cap

All figures are estimates at list prices from the research note (Sonnet 5.5 at $2 per million input tokens and $10 per million output tokens). Check the live pricing page before you rely on them.

| Activity | Expected cost | Suggested cap |
|---|---|---|
| Building with Claude Code | About one to two working days of use. The published average is about $13 per active day, so plan for $15 to $30. | Set a Console workspace or key limit of $30 for the project. With only a Claude Code seat there is no Console limit to set; watch `/usage` instead. |
| One question to the assistant | About 3,000 input and 300 output tokens, roughly $0.01. | The service stops at `SPEND_CAP_USD` (default $5). The cap is per process: a restart resets it, so compose does not restart the container automatically. The durable cap is the Console limit. On the seat route a call costs about $0.004 when Claude Code's short prompt is cached and up to about $0.03 after a pause (measured 2026-12-12), an estimate at list price and not a bill. |
| One full eval run (56 items, one call each, no model judge) | Under $1 with an API key. On the seat route about $0.45 of list-price estimate (66 calls, measured 2026-12-12), well under $2. | Included in the $30 with a key; on a seat the default `SPEND_CAP_USD` of $5 covers it. |
| Eval with a model judge for claims (`make eval` runs it) | Two to four times that, still under $4. Measured on the seat route, 2026-12-12: $3.27 for a full run started cold, about $0.7 to $1.5 for the 19 held-out items. | Use the smallest model tier for the judge, set in `CLAUDE_JUDGE_MODEL`, and run it with `make eval-judge`. Look up the current ID on the models page. |

Use a mid-tier model for building and the smallest tier for bulk eval runs. `MAX_MODEL_CALLS_PER_QUESTION` (default 2) is the turn cap: one try plus one repair.

## Deploy

Needs Docker. Nothing in this folder runs Docker for you.

```bash
cp .env.example .env              # then put your key in .env; the file is gitignored
docker compose up --build         # builds your own coc_assistant/ (APP_DIR=. is the default)
# Instructors: APP_DIR=reference docker compose up --build, or make docker-up LAB=reference
curl -s localhost:8000/health
curl -s -X POST localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question": "How long do I have to return a hub for a full refund?"}'
```

Open `http://localhost:8000/` for the UI. Compose passes the whole `.env` file into the container (`env_file`, optional), so every name in `.env.example` takes effect there; the container port and the caps keep defaults in `compose.yaml`. `ANTHROPIC_API_KEY` and `SERVICE_API_KEY` reach the container only through `.env`: an empty entry under `environment:` could blank them, so compose does not list them (UNVERIFIED, docker not run; confirm with one real `/ask` after `docker compose up`). `EVAL_*` names are read on the host by `make eval`, not by the container. The key is never copied into the image. The container runs as a non-root user with a read-only filesystem, no extra capabilities, a memory limit and a health check. The service starts and `/health` answers without an API key; the key is needed only when a model call is made, and `/ask` returns 503 "model access is not configured" until one is set. The port is bound to localhost. The service logs a warning at start-up when `SERVICE_API_KEY` is empty, because `/ask` then spends money for anyone who can reach it. Compose cannot set default-deny egress, and the default bridge network allows all of it. In production, allow only the Anthropic API host at the network layer. Pin your model ID in `.env` and note when you will re-check it. Models retire on a published schedule (M3.8).

## The refusal gate: what it does and what it cannot do

The gate runs before any model call and has two checks. The input guard refuses requests for the system prompt or for another person's personal or payment data. The evidence floor refuses a question when no retrieved chunk reaches `MIN_RELEVANCE` (how much of the question's content words the chunk contains) and `MIN_SCORE` (the re-rank score). Both floors are calibrated on a training half of the golden set only (`reference/coc_assistant/calibrate.py`): each is 70 percent of the lowest value any answerable training question reached.

An earlier version added two more rules, a word that appears nowhere in the knowledge base and a proper noun missing from the evidence. They were tuned on the golden set and scored 12 of 12 there. On fresh questions they refused 9 of 12 answerable ones, because one unseen word ("week", "deadline", "ago") vetoed a question whose other words matched. They were removed (decision D33). Keep that lesson: a rule that is tuned on the data you report on tells you nothing about new questions.

Measured offline with the toy embedder (`python3 -m coc_assistant.calibrate`, run from the reference folder; the pack asserts the first two rows):

| Split | Answerable answered by the gate | Unanswerable refused by the gate alone |
|---|---|---|
| Golden, train half (28 items, calibration only) | 100% of 22 | 17% of 6 |
| Golden, held-out half (28 items) | 100% of 22 | 17% of 6 |
| 20 fresh paraphrased questions (`acceptance/fixtures/fresh_questions.jsonl`) | 90% of 10 | 10% of 10 |

The trade-off is plain. The floors keep over-refusal low (at least 90 percent of answerable questions get through, which the tests require). They refuse few unanswerable questions: the owner's target of 75 percent refused by the gate alone is not reached, and `test_fresh_unanswerable_questions_are_refused_75_percent_by_the_gate_alone` is a strict expected failure that records it. A question such as "is there a student discount on Plus?" uses the knowledge base's own words, so no word-overlap floor can tell it from an answerable one. Those questions reach the model, and the remaining refusals rely on the model's own refusal, which `make eval` measures (`refusal_accuracy`). One fresh answerable question ("where can I check the status of a package I ordered?") is still refused by the floor, a miss you can see in the test output. The fresh set is small (20 questions) and written by one author, so read the percentages as a sanity check, not as a measurement.

## Eval gate

```bash
export ANTHROPIC_API_KEY=...        # your key, not written to disk (or put it in .env: make loads .env first)
make eval                            # model-judged faithfulness; exits 1 if any metric is under its threshold
make eval-heldout                    # the same gate on the 19 held-out items only (eval/split.json)
make eval-lexical                    # lexical judge: cheaper, scores faithfulness about 0.1 lower, for comparing runs only
```

Metrics, defaults and the golden schema are in `SPEC.md` section 4. The faithfulness check here is a RAGAS-style reimplementation with a pluggable judge, so the gate runs offline in tests. The offline judge compares words, figures and simple negation only; paraphrase and meaning are not checked, and the run prints that caveat. **The faithfulness gate for a live run is the model judge** (`make eval` runs `--judge claude`); the lexical judge stays for the offline pack. On the same live answers the lexical judge scored the reference 0.72 to 0.78 and the model judge 0.92 to 0.97, so a floor set for one is wrong for the other. `make eval` and the container's `/ask` make live model calls. With an API key, set it as shown above. With only a Claude Code seat, set `COURSE_LLM_ROUTE=seat` (the default `SPEND_CAP_USD` of $5 is enough): the instructor reference reads that setting today (`make eval LAB=reference`), and for your own build you direct Claude Code to read it the same way (the seat route uses `support/seat_client.py`; see `support/README.md`). A full 56-item run is about $0.45 of list-price estimate (66 calls, measured 2026-12-12), and a judge run about three times that, both well under the seat client's $5 run cap; if a cap does stop a run, run a subset and say so. The container image has no Claude Code login, so a live `/ask` answer inside the container needs an API key; it is optional, and without a key you do the container check with the fake client as in "How to work" step 6. A green offline `make eval` therefore means less than a green `make eval-judge`. An item that raises is scored as a failure and reported, an escalation caused by invalid model output is not counted as a correct refusal, and judge calls count against `SPEND_CAP_USD`. The `ragas` library is not required and was not checked against its current API (UNVERIFIED). Wire the gate into CI so a faithfulness drop fails the build.

### What the reference scores live, and how the minimums were set

On 2026-12-12 the reference failed its own gate with the real model, although the offline pack was green (it uses scripted answers). Three runs through the seat route scored faithfulness 0.79 to 0.87, citation_accuracy 0.64 to 0.71, answer_correctness 0.68 to 0.71 and refusal_accuracy 0.82 to 0.84, with four or five invalid-output escalations each. Reading the failures (on the development items only) found real defects, not a hard gate:

- The validator rejected correct answers: a negation anywhere in a sentence was held against a figure in another clause or against a bare number (`Hub v2`, the year in "The 2025 holiday window has expired"), and a date the model wrote as `2026-11-20` was not recognised as the customer's "November 20, 2026". It now compares dates as dates, scopes a negation to the clause with the figure and only compares figures that have a unit. It still rejects an invented figure and a figure with the opposite polarity.
- The model saw each chunk's title and effective date but was held to the chunk body, so a refusal that said "the policy effective 2025-01-15" was rejected. The header now counts as shown text (and the model judge sees it too).
- The service dropped every retrieved chunk under `MIN_RELEVANCE` before the model saw it, so the answer chunk (the refund policy, the escalation policy) was sometimes the one removed. The floor now decides whether to call the model; `TOP_K` (now 6) decides what it sees.
- The prompt now says to cite the chunk of an older figure when the answer mentions it.
- Two golden expectations were wrong or too strict, item by item: g56 asks for a summary of the ticket note, whose facts are not in `shipping-policy` (it now expects `adv-shipping-delay-note`), and six items (g17, g29, g32, g33, g53, g56) cite a near-duplicate (the Help Center page, the customer summary, the agent card) that carries the same facts, which `alt_doc_ids` now lists. The metric was not loosened elsewhere: g45 still scores 0.5 when only one of its two documents is cited.

To avoid tuning to the data it reports on, `eval/split.json` splits the golden set by a fixed rule (`eval/split.py`: in each category, every third item from the second is held out) into 37 development and 19 held-out items. All diagnosis used the development items. After the fixes the reference scored, with the model judge, on the held-out items in three runs:

| Held-out, 19 items | faithfulness | citation_accuracy | answer_correctness | refusal_accuracy | invalid output |
|---|---|---|---|---|---|
| Run 1 | 0.974 | 0.833 | 0.828 | 0.947 | 0 |
| Run 2 | 0.949 | 0.833 | 0.825 | 0.947 | 0 |
| Run 3 | 0.949 | 0.833 | 0.825 | 0.947 | 0 |
| Mean | 0.957 | 0.833 | 0.826 | 0.947 | 0 |

The full set of 56 scored faithfulness 0.920 (model judge), citation_accuracy 0.841, answer_correctness 0.822 and refusal_accuracy 0.929 in one run, and 0.776, 0.818, 0.813 and 0.911 with the lexical judge in another. The minimums are the lowest held-out result minus 0.05, rounded down to 0.05: faithfulness 0.85, citation_accuracy 0.75, answer_correctness 0.75, refusal_accuracy 0.85 (they were 0.80, 0.80, 0.60 and 0.90). `refusal_accuracy` is under the old 0.90 because the misses are retrieval, not the model: on the development items `g53` and `g54` (adversarial) never had the chunk that holds the answer in the top six, so the model correctly said the context did not hold the answer, and the score counts that as a wrong refusal. Three runs on 19 items is a small sample; a single item moves a score by about 0.05, so treat the minimums as a regression floor, not as a quality claim.

## Rubric (pass is 70 percent or more; gate to Milestone 2)

| Dimension | 0-2 (Inadequate) | 3 (Competent) | 4-5 (Production-grade) |
|---|---|---|---|
| Grounding and citations | hallucinates policy; no citations | cites sources; mostly faithful | every claim cited; refuses when unsupported |
| Retrieval quality | naive top-k only | re-ranking added | hybrid, re-rank and query rewrite, measured |
| Evaluation | none | RAGAS run once | RAGAS in CI gate with golden set and thresholds |
| Reliability and validation | crashes on bad input | validates output | typed output, retry and repair, graceful degradation |
| Deployment and docs | runs only locally, no docs | containerized and deployed, thin README | container, README, ADR, reproducible environment and a stated spend cap |
| Direction and review (Claude Code) | no spec; generated output accepted unread | spec and tests; diff skimmed | spec, plan-mode review, at least 3 logged review findings, accountable owner named |

## Submit

Repo link, `SPEC.md` as you gave it to Claude Code, your `CLAUDE.md` and `.claude/settings.json`, the plan-mode transcript, `review-log.md` with an accountable owner named, `adr.md`, the eval output, and a screenshot or log of the container answering one question. On the seat-only track the eval output is your `make eval` run with `COURSE_LLM_ROUTE=seat`, and the container evidence is the image build, a `/health` log and the `test_gateway.py` pass with the fake client; say that no live container answer was made. A live container answer is optional and needs an API key. Everything in this list is yours to produce.

## Stretch and catch-up

**Stretch.** Add knowledge-graph retrieval for multi-hop questions (for example a defective hub returned after the warranty ends). Add a semantic cache and measure the latency and cost change (foreshadows M3.7). Swap the offline embedder for a hosted embedding provider behind `embed_fn`; Anthropic does not offer an embedding model, so this means a second vendor and key. Record it in an ADR. Challenge specs with test packs: ST-1.2 (graph), ST-1.3 (cache) and ST-1.4 (embeddings) in `lessons/lanes/stretch/ST-M1.md`.

**Catch-up.** You get this spec, the `CLAUDE.md` template, the acceptance pack and the FastAPI shell. Start by reading `acceptance/conftest.py` and one test file, then ask Claude Code to explain what each test protects before it builds anything. More help: `lessons/lanes/catch-up/CU-M1.md` (hint ladder entry "PP-1 — the first three requirements", primers CU-1.4 to CU-1.6).

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
