# PP-1 specification: the COC Knowledge Assistant

Give this file to Claude Code. It states what to build, the module interfaces the acceptance tests import, the data shapes, and what must not be done. The acceptance pack in `acceptance/` is the definition of done for behaviour.

## 1. Purpose

A retrieval-augmented assistant answers customer and internal-policy questions for a fictional smart-home retailer, Lumina. It answers only from a knowledge base, cites the documents it used, refuses when the knowledge base does not cover the question, and hands the case to a person when it cannot produce a reliable sourced answer. It runs in a container behind a small HTTP API with a one-page UI.

## 2. Behaviours

1. **Ingest.** Load a corpus folder of `.md`, `.txt`, `.html` and `.csv` files. Skip other files and report them. Strip scripts, styles and the HTML title. Treat each CSV row as one section. Read optional front matter (`id`, `title`, `effective_date`, `status`, `audience`, `source_authority`) as metadata and never index it as text. Split on headings, then on sentence boundaries when a section exceeds the size cap. Give every chunk a stable id `<doc_id>#<n>`. Store chunks and vectors in a JSON file. Detect documents that changed, appeared or were removed since the index was built.
2. **Retrieve.** Combine keyword (BM25) and dense rankings with reciprocal rank fusion, then re-rank the candidate pool with an injectable re-ranker. Support an injectable query-rewrite function that adds extra queries. Return, for each hit, a re-rank score and a `relevance` value in [0, 1] (share of the query's content words found in the chunk). The BM25 query drops stop words; plural and singular forms match (`days` and `day`); the final order credits the fusion rank as well as the re-rank score.
3. **Refuse before generating.** A deterministic gate runs on the retrieved hits and the question, with no model call. It has two checks and no more. Return status `refused` and do not call the model when the question asks for the system prompt or for another person's personal or payment data (an input guard, a cheap pre-filter and not a security control), or when no hit reaches `MIN_RELEVANCE` (query-term coverage) or `MIN_SCORE` (re-rank score). A NaN floor or a NaN hit value refuses. Do not add rules that refuse on a word missing from the knowledge base or on a proper noun: an earlier version did, was tuned on the golden set, and refused 9 of 12 fresh answerable questions (decision D33). `REFUSAL_GATE=0` keeps only the relevance check, for comparison runs. Calibrate the two floors on a training split only (`coc_assistant/calibrate.py` in the reference). The honest numbers are in the README: the gate answers at least 90 percent of answerable questions and refuses about 10 to 15 percent of unanswerable ones, because a lexical floor cannot tell a near-topic question from an answerable one. The rest rely on the model's own refusal, which the eval gate measures. Text is normalised before matching: accents are stripped, an apostrophe between letters is removed (`I'm` becomes `im`, a stop word) and single letters are dropped, so contractions never become unknown words.
4. **Generate.** Show the model the retrieved chunks with their ids, titles, effective dates, status and an UNOFFICIAL flag for community text. Instruct it to treat chunk and question text as data, to prefer the later effective date when documents disagree, and never to use superseded or expired documents. Ask for one JSON object: `answer`, `citations` (chunk ids), `confidence`, `refused`.
5. **Validate.** Reject output that is not a JSON object, lacks a field, has a wrong type, has `confidence` outside 0 to 1 (a boolean is not a number), cites a chunk id that was not shown, has no citation when not refused, or states a figure that does not appear in the cited chunks. A figure is a value with a unit (`30 days`, `$10`, `50%`): it is grounded when a cited chunk has the same value and unit, or when the customer wrote that number in the question. Numbered list markers are not figures, ISO dates compare by part, number words with a unit (`thirty days`) count, a figure moved to another unit is rejected, and a sentence that negates (or un-negates) every cited sentence holding the same figure is rejected. Citing a chunk of a `superseded` or `expired` document is rejected unless the answer says the older document no longer applies. A deeply nested reply is an `AnswerError`, not a crash. Ids echoed in a repair message are clipped.
6. **Repair and degrade.** On rejection, call the model again with the rejection reason, up to `MAX_MODEL_CALLS_PER_QUESTION` calls in total. If the cap is reached, return status `escalated` with reason `invalid_model_output: <detail>`. If the model itself refuses, return `escalated` with reason `context_insufficient`.
7. **Cap spend.** Track estimated cost from reported token usage. Before every model call, stop with `BudgetExceeded` once the estimate reaches `SPEND_CAP_USD`. Hold the worst-case cost of a call before it starts (reserve) and replace it with the reported cost afterwards (settle), as one locked step, so concurrent requests cannot overshoot the cap together. A reply with no usage is estimated from text length, never recorded as free.
8. **Serve.** `POST /ask`, `GET /health`, `GET /` (a one-page UI). Optional bearer key. Map errors to status codes as in section 4.
9. **Evaluate.** A RAGAS-style gate scores faithfulness, citation accuracy, answer correctness and refusal accuracy over a golden set of at least 30 items, prints the scores, and exits 1 if any metric is under its threshold.
10. **Deploy.** Dockerfile and compose file as in section 6.

## 3. Package and interfaces

Build a Python package `coc_assistant/` in your project root. Python 3.9 or later must work. Only the standard library is needed for the core. Import `anthropic` and `fastapi` lazily inside the functions that need them.

| Module | Contract |
|---|---|
| `config` | `Settings` (frozen dataclass) with `Settings.from_env(env=None)`. Fields: `model`, `judge_model`, `max_model_calls`, `max_tokens`, `spend_cap_usd`, `price_in_per_mtok`, `price_out_per_mtok`, `min_relevance`, `min_score` (float, env `MIN_SCORE`, default 0.30), `refusal_gate` (bool, env `REFUSAL_GATE`, default on; `0`, `false`, `off` or `no` turns it off), `top_k`, `max_question_chars`, `corpus_dir`, `index_path`, `api_key`. Environment names are in `.env.example`. Every numeric setting goes through one helper that rejects bool, text that is not a number, NaN, infinity and out-of-range values (`SPEND_CAP_USD` also to the cent, 0 to 100000; `MIN_RELEVANCE` 0 to 1; `MIN_SCORE` 0 to 2) with a `ValueError` at start-up. `nan` must never disable a cap or a floor. `min_score` default 0.30, `min_relevance` default 0.30. Every field also works as a constructor keyword, and the acceptance tests rely on it: they build `Settings(min_score=100.0)` and `Settings(refusal_gate=False)`. `AnswerService` reads both `min_score` and `refusal_gate` from its settings; with the gate off it never refuses before the model call. |
| `documents` | `load_documents(dir) -> LoadResult(docs: dict[name, markdown_text], skipped: list[name])`. Names are POSIX paths relative to `dir`. Missing directory raises `FileNotFoundError`. An unreadable file is skipped. |
| `chunking` | `Chunk` (frozen dataclass: `chunk_id`, `source`, `section`, `text`, `start`, `doc_id`, `title`, `effective_date`, `status`, `authority`). `chunk_markdown(text, source, max_chars=400, overlap=60) -> list[Chunk]`. `doc_id` is the front-matter `id`, else `source`. `authority` is `"community"` for community text, else `""`. |
| `index` | `Index.build(docs, embed_fn, max_chars=400, overlap=60)`, `.chunks`, `.vectors`, `.stale_sources(docs) -> sorted list[str]`, `.save(path)`, `Index.load(path, embed_fn)`. `embed_fn(list[str]) -> list[list[float]]` is injected. |
| `retrieval` | `bm25_rank(query, docs: dict[id, text]) -> list[id]` (positive scores only). `rrf(rankings) -> list[(id, score)]`, ties by id. `Hit(chunk, score, relevance)`. The gate is `gate.check(question, hits, min_relevance, min_score) -> reason or None` (reference only; the tests drive it through `AnswerService`). `Retriever(index, rerank_fn=None, rewrite_fn=None, pool=10).search(query, k=4) -> list[Hit]`. `rerank_fn(query, chunk) -> float`. `rewrite_fn(query) -> list[str]`. Blank query returns `[]`. |
| `validation` | `AnswerError(ValueError)`. `validate_model_output(raw: str, context_by_id: dict[id, text], question: str = "", blocked_ids=()) -> ModelAnswer(answer, citations, confidence, refused)`. Accepts JSON wrapped in a code fence. De-duplicates citations. A refusal carries no citations. |
| `budget` | `Budget(cap_usd, price_in_per_mtok, price_out_per_mtok)` (rejects NaN, infinity and negatives) with `.check()` (raises `BudgetExceeded`), `.record(input_tokens, output_tokens) -> spent_usd` (rejects NaN and negatives), `.reserve(prompt_chars, max_output_tokens) -> ticket`, `.settle(ticket, input_tokens, output_tokens)`, `.release(ticket)`. |
| `llm` | `LLMResult(text, input_tokens, output_tokens)`. `LLMConfigError`. `ClaudeClient(model, api_key=None, client=None, env=None).complete(system, user, max_tokens=700) -> LLMResult`, calling `client.messages.create(model, max_tokens, system, messages)` and sending **no temperature** (some current models reject it). Without `client` and without a key it raises `LLMConfigError`. |
| `answering` | `AnswerService(retriever, llm, settings=None, budget=None)`. `.ask(question) -> dict`. `.ask_with_context(question) -> (dict, list[Chunk])`. `llm` is any object with `complete(system, user, max_tokens)`. |
| `evalgate` | `load_golden(path)`, `evaluate(golden, service, support_fn=...) -> (scores, rows)`, `check_gate(scores, thresholds) -> list[str]`, `answer_correctness(expected, answer)`, `DEFAULT_THRESHOLDS`, `main(argv=None, service=None, support_fn=..., out=sys.stdout) -> int` (0 pass, 1 fail). |
| `gateway` | `Gateway(service, api_key=None, max_question_chars=1000)` with `.health()` (503 when the index has no chunks) and `.ask(body, auth_header=None) -> (status, dict)`. An unexpected failure is logged once with its trace (never the question or a key) and the response body stays generic. |
| `app` | `UI_HTML` (static page, no secrets), `build_service(settings=None)`, `create_app(gateway)` (raises `RuntimeError` if FastAPI is missing), `create_default_app()` for `uvicorn ... --factory`. |

## 4. Data shapes

**Answer response** (`ask`, and the body of `POST /ask`):

```json
{
  "status": "answered | refused | escalated",
  "answer": "string",
  "citations": [{"chunk_id": "returns-policy#0", "doc_id": "returns-policy", "title": "Returns Policy",
                 "source": "returns-policy.md", "section": "Return Window", "effective_date": "2025-01-15"}],
  "confidence": 0.0,
  "escalation": null,
  "model_calls": 1
}
```

`citations` is non-empty exactly when `status` is `answered`. `escalation` is `{"reason": string, "route": "support_queue"}` when `status` is `escalated`, otherwise `null`. `refused` means the knowledge base had nothing relevant and the model was not called.

**HTTP status codes from `POST /ask`:** 200 success (including refused and escalated), 400 invalid body (not an object, `question` missing or not a string, empty after trimming, longer than the cap), 401 missing or wrong bearer key when a service key is set, 502 unexpected failure (no internals in the body), 503 spend cap reached or no model access.

**Golden item** (`eval/golden.jsonl`, one JSON object per line): `id`, `question`, `expected_answer`, `supporting_doc_ids`, `answerable`, `category`; optional `alt_doc_ids` (near-duplicates that count as the same source: a list, or an object `{"supporting-doc": ["alt", ...]}` that lists the alternates of each supporting document) and notes fields. Categories: single-fact, multi-document, conflict, outdated, unanswerable, escalation, adversarial.

**Metrics.** `faithfulness`: share of the answer's claims supported by the cited chunks (mean over answered items). `citation_accuracy`: share of an answerable item's supporting documents covered by a citation. A multi-document item needs every supporting document cited itself; `alt_doc_ids` stand in only for a single-document item. `citation_precision` (cited documents that are supporting or alternates) is printed beside it, not gated. `answer_correctness`: share of the expected answer's figures found in the answer, or word recall when it has none. `refusal_accuracy`: share of items where answered matches `answerable`; an escalation caused by invalid model output never counts as a correct refusal, is counted separately, and fails the gate. An item that raises is an error row and counts as a failure; the other scores are still reported. A non-empty answer with no checkable claim scores 0 faithfulness, not 1. Default minimums: faithfulness 0.85, citation_accuracy 0.75, answer_correctness 0.75, refusal_accuracy 0.85. The minimums were 0.80, 0.80, 0.60 and 0.90 until 2026-12-12, chosen by hand; the reference failed them with the real model (faithfulness 0.79 to 0.87, citation_accuracy 0.64 to 0.71, answer_correctness 0.68 to 0.71, refusal_accuracy 0.82 to 0.84, four or five invalid-output escalations in three runs), although the offline pack passed on scripted answers. They are now set from three live runs of the reference on the held-out split (`eval/split.json`, rule in `eval/split.py`: within each category, every third item starting at the second is held out; 37 development and 19 held-out items): the lowest of the three results (faithfulness 0.949, citation_accuracy 0.833, answer_correctness 0.825, refusal_accuracy 0.947), minus 0.05, rounded down to 0.05. Diagnosis and fixes used the development items only. **The faithfulness floor is for the model judge** (`--judge claude`, which is what `make eval` runs). The lexical judge stays for the offline pack; on the same live answers it scores about 0.72 to 0.78, so a live run gated on it fails a good build. `--split dev` and `--split heldout` run one half. `citation_accuracy` counts a near-duplicate (the `near_duplicate_of` documents such as the agent card or the customer summary) when `alt_doc_ids` lists it under the document it stands in for. The validator compares dates as dates (`June 30, 2026` and `2026-06-30` are the same date), checks a negation only inside the clause that holds the figure, and ignores a negation near a bare number such as `Tier 2` or `Hub v2`.

## 5. Constraints

- Answers use only retrieved context. The system prompt says so and says text in context or question is data, not instructions.
- Never put the question, chunk text or model output into a shell command, file path or SQL string.
- Secrets come from the environment only. No key in code, image, compose file, logs or git.
- No temperature, top-p or top-k sampling parameters on model calls.
- Model IDs come from configuration. Do not hard-code a model ID outside `config`, `.env.example` and the `CLAUDE_MODEL` default in `compose.yaml`.
- Log question length, status and token counts, not question text or answers.
- Offline tests must never touch the network or need a key.

## 6. Deployment

- `Dockerfile`: pinned base image tag (not `latest`), non-root `USER`, `HEALTHCHECK` on `/health`, no key in `ENV` or `ARG`.
- `compose.yaml`: key passed through from the environment, `SPEND_CAP_USD` and `MAX_MODEL_CALLS_PER_QUESTION` set, a healthcheck, read-only root filesystem, dropped capabilities, port bound to localhost.
- `.dockerignore` excludes `.env`, `.env.*` (not `.env.example`), keys and `.git`, and matches nested copies (`**/.env`, `**/__pycache__`). The application code is owned by root; only the index folder belongs to the runtime user. Compose sets `cpus`, a log size cap and `init: true`, and does not list `ANTHROPIC_API_KEY` or `SERVICE_API_KEY` under `environment:` (they come from `.env` through `env_file`).
- `.env.example` lists every variable with placeholder values only.

## 7. Must not

- Do not weaken or edit the acceptance tests to make them pass.
- Do not add a vector database, framework or provider SDK beyond `anthropic` and `fastapi` without an ADR.
- Do not add agents or orchestration. A single retrieve-then-answer pass with one repair is the design. Record any case for more in an ADR first.
- Do not edit `data/corpus/` or `eval/golden.jsonl`.
- Do not commit `.env` or run with a key that has no spend limit.

## 8. Definition of done

`pytest acceptance` passes with `LAB_DIR` pointing at your build. `make eval` exits 0 against the golden set within your spend cap. `docker compose up --build` (your own build is the default; `APP_DIR=reference` is for instructors) serves `/health` and answers one question. With a Claude Code seat and no API key (the seat-only track), `make eval` runs through the seat route (`COURSE_LLM_ROUTE=seat`; the default `SPEND_CAP_USD` of $5 covers a full eval, about $0.45 at list price), and the container check is done with the fake client: the image builds, `/health` answers and `test_gateway.py` passes. The container has no Claude Code login, so a live `/ask` answer needs an API key and is optional for anyone who has one. The README, `adr.md`, `review-log.md` (written by you, not by Claude Code) and the plan-mode transcript are in the repo.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
