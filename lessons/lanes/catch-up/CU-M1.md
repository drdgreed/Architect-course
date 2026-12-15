# CU-M1 — Catch-up lane for Milestone 1 (Retrieval and Grounding)

**Lane:** Catch-up | **Milestone:** 1 | **Supports:** Core lessons M1.1 to M1.4 and project PP-1
**Effort:** about 11.5 hours (diagnostic 0.5h, six primers 11h; the hint ladder is a reference you open only when stuck)
**Spec version:** 0.2 | **Facts last checked:** see Sources (taken from the M1.1 to M1.4 Sources tables, not re-read for this file)

---

## Who should use this

The Core course assumes you can read and review code, use Git and the command line, and follow basic HTTP and JSON. Milestone 1 then asks you to direct Claude Code to build prompt harnesses, a tool-use loop, a retrieval pipeline, and a RAG evaluation gate, and to review what it writes. Review is where newer engineers get stuck, because you cannot catch a wrong `tool_result` placement or a swapped precision and recall unless you know what the right one looks like.

This lane gives you six short primers that teach exactly those review skills, each with a worked example, a micro-exercise and offline tests. It does not replace any Core lab and it does not do the Core work for you. It makes the Core labs reachable.

**Start with the diagnostic below.** If you score 9 or 10, skip this lane. If you miss items, the table sends you to the primers that cover them.

### Objectives

| ID | Objective | Bloom |
|----|-----------|-------|
| `cLO-1.1` | Validate a JSON value against a small schema by hand, and explain why a schema guarantees shape but not truth. | Apply |
| `cLO-1.2` | Trace a tool-call round trip in a transcript and spot a misplaced or missing `tool_result`. | Analyze |
| `cLO-1.3` | Compute accuracy, a confusion matrix, precision and recall by hand, and say what a golden set is for. | Apply |
| `cLO-1.4` | Compute cosine similarity by hand, chunk a document, and rank a tiny corpus by top-k. | Apply |
| `cLO-1.5` | Read a RAG pipeline end to end and name the module that owns each stage. | Understand |
| `cLO-1.6` | Sort a failed run into prompt, retrieval, tool, refusal or truncation failure from its trace. | Analyze |

### The pack

Everything runs offline with Python 3.9 or later and `pytest`. No key, no network, no real data.

```text
lessons/lanes/catch-up/packs/cu_m1/
  conftest.py            test setup (LAB_DIR picks which folder holds the code under test)
  toy_embed.py           provided: an offline toy embedder (not an exercise)
  pipeline_given.py      provided: a tiny ingest, chunk, embed, store, retrieve pipeline (read it in CU-1.5)
  data/                  transcripts, traces, a small labelled set, a small golden set, a three-file corpus
  test_cu1_schema.py ... test_cu6_diagnose.py     the acceptance tests, one file per primer
  reference/             instructor solutions; do not open before you have tried each exercise
```

To work on an exercise, copy the pack folder without `reference/` into your own folder. Put your file next to the tests (for example `schema_check.py`) and run:

```bash
LAB_DIR=. python3 -m pytest -q test_cu1_schema.py
```

You may write the micro-exercises yourself or direct Claude Code to write them against the tests. For the first two primers, write them yourself: the point is that the logic becomes familiar. Either way, read every line before you move on and be able to say what it does. The maintainers run the pack against `reference/` with `LAB_DIR=reference python3 -m pytest -q -p no:cacheprovider -o addopts=''`.

---

## Diagnostic (`CU-DX`, 0.5h)

Answer on paper without looking anything up. Then open the key.

1. A schema requires `category` and `reason`, allows only the values `REFUND_ELIGIBLE`, `EXCHANGE_ONLY` and `INSUFFICIENT_INFO` for `category`, and sets `additionalProperties` to `false`. A reply is `{"category": "EXCHANGE_ONLY", "note": "ok"}`. How many errors should a validator report, and what are they?
2. The API returns text `{"category": "EXCH` with `stop_reason` of `max_tokens`. What does your code do first, and why?
3. Claude answers with two `tool_use` blocks, ids `toolu_a` and `toolu_b`. Which messages do you append before the next request, and what is in each?
4. A tool you called raised an exception. What should the next request contain?
5. A classifier scores 18 of 20 messages right. All 18 are the common label. The two it missed were the only two messages with a rare label. What is the accuracy, and what is the recall for the rare label?
6. A retrieval returns chunks `a`, `b`, `c`, `d`. The relevant chunks are `a` and `c`. What are precision and recall?
7. What is the cosine similarity of `[2, 0]` and `[5, 0]`? Of `[1, 0]` and `[0, 3]`?
8. You cut a 10-character text into windows of size 4 with overlap 1. How many windows, and where does each start?
9. The right policy paragraph exists in the corpus. The assistant's answer is wrong, and the retrieved chunks do not include that paragraph. Which layer failed?
10. An assistant answers fluently and cites a source label that was never in the prompt. Which stage of the pipeline should have caught it?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

**Where to go next**

| If you missed item | Read |
|---|---|
| 1, 2 | CU-1.1 |
| 3, 4 | CU-1.2 |
| 5, 6 | CU-1.3 |
| 7, 8 | CU-1.4 |
| 10 | CU-1.5 |
| 9 | CU-1.6 |

Missing one item from a pair means read that primer. Missing both means read it and do both micro-exercises.

| Primer | Time | Needed before |
|---|---|---|
| CU-1.1 JSON Schema and validation by hand | 1.5h | M1.1 Lab 2, PP-1 validation |
| CU-1.2 Anatomy of a tool-call round trip | 2h | M1.2 Lab 1 |
| CU-1.3 Accuracy, precision, recall, golden sets | 2h | M1.1 Lab 3, HW-1.1, M1.4 Lab 4 and 5, HW-1.4 |
| CU-1.4 Vectors, cosine, chunking, top-k | 2.5h | M1.3 Labs 1 to 3 |
| CU-1.5 Reading a RAG pipeline end to end | 1.5h | M1.3 Lab 3, M1.4, PP-1 |
| CU-1.6 Reading error traces and refusals | 1.5h | M1.2 Lab 3, M1.4 Lab 3 and 4, PP-1 |

---

## CU-1.1 — JSON Schema and validation by hand (1.5h)

**Pack:** `test_cu1_schema.py` (your file: `schema_check.py`). **Objective:** `cLO-1.1`. **Supports:** M1.1 Lab 2, PP-1 requirement "structured, validated answers".

### Concept

JSON has six kinds of value: string, number, boolean, null, array and object. A **schema** is a JSON document that describes which values are allowed. Four keywords do most of the work:

- `type`: what kind of value it is (`"string"`, `"integer"`, `"number"`, `"boolean"`, `"object"`, `"array"`, `"null"`).
- `properties`: for an object, a schema for each named field.
- `required`: a list of field names that must be present.
- `enum`: a closed list of allowed values.

Two more that you will meet: `additionalProperties: false` rejects fields the schema did not name, and `items` describes every element of an array.

A **validator** walks the value and the schema together and returns a list of the places they disagree. An empty list means valid. A good error names the path (`$.category`) and the problem, so a person or a retry prompt can act on it.

Why does structured output need this? Anything that feeds downstream code needs a contract, and free text is not one. Anthropic documents JSON outputs and strict tool use that constrain the reply to a schema ([structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)). Three limits remain, and M1.1 teaches you to design around each:

1. A schema guarantees **shape, not truth**. `INSUFFICIENT_INFO` is a valid value even when the policy did answer the question.
2. The same page says a refusal (`stop_reason: "refusal"`) or a `max_tokens` cut-off can produce output that does not match your schema. Check `stop_reason` first.
3. The SDK helpers may drop constraints such as `minimum` into field descriptions, so keep a validator of your own.

Two traps will bite you when you review generated validators. In Python, `True` is an `int`, so a naive check lets `true` pass as a number. And a validator that stops at the first error hides the second one a retry prompt would need.

**So what:** the schema narrows what can go wrong; your validator and your `stop_reason` check catch the rest.

### Worked example

Schema for a support ticket:

```json
{"type": "object",
 "properties": {"priority": {"type": "string", "enum": ["low", "high"]},
                "hours": {"type": "integer", "minimum": 1}},
 "required": ["priority", "hours"],
 "additionalProperties": false}
```

| Value | Result | Why |
|---|---|---|
| `{"priority": "high", "hours": 4}` | valid | every rule holds |
| `{"priority": "urgent", "hours": 4}` | `$.priority: 'urgent' is not one of ['low', 'high']` | not in the enum |
| `{"priority": "low"}` | `$: missing required field 'hours'` | `required` |
| `{"priority": "low", "hours": "4"}` | `$.hours: expected integer` | a string is not an integer |
| `{"priority": "low", "hours": 0, "team": "x"}` | two errors: `$: unexpected field 'team'` and `$.hours: below minimum 1` | all problems are reported |

Notice the wrong-type case reports one error and does not also complain about `minimum`: once the type is wrong, the other rules for that value are meaningless.

### Micro-exercise 1.1a (by hand, 15 min)

Using the schema above, write the errors for each value. Then open the key.

1. `{"priority": "low", "hours": true}`
2. `{"hours": 2.5}`
3. `[]`
4. `{"priority": "high", "hours": 3, "priority2": "low"}`

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Micro-exercise 1.1b (code, 45 min)

Create `schema_check.py` with three functions, then make `test_cu1_schema.py` pass (34 cases).

```text
is_type(value, type_name) -> bool        for the seven type names; a bool is NOT an integer or a number;
                                         an unknown type name raises ValueError.
validate(value, schema, path="$") -> list[str]
                                         supports type, enum, minimum, maximum, required, properties,
                                         additionalProperties false, items. Errors start with the path
                                         ("$.category", "$.ids[1]"). Report every problem, except that a wrong
                                         type stops further checks on that value.
check_reply(raw, schema, stop_reason="end_turn") -> (parsed_or_None, errors)
                                         look at stop_reason BEFORE parsing: refusal and max_tokens return
                                         (None, [message naming the stop reason]). Then parse JSON, then validate.
                                         NaN and Infinity are not valid JSON; an enum member is compared by type
                                         (True is not 1); a reply nested too deeply returns an error, not a crash.
```

**Review (write one line each):** which test would catch a validator that lets `true` pass as a number? Which one catches a retry loop that parses a cut-off reply?

---

## CU-1.2 — The anatomy of a tool-call round trip (2h)

**Pack:** `test_cu2_transcript.py` (your file: `transcript.py`). **Objective:** `cLO-1.2`. **Supports:** M1.2 Lab 1, Lab 3 and Lab 6.

### Concept

A model cannot run your code. With the Messages API you own the loop: you send a request, Claude replies, and if it wants a tool it says so, you run the tool, and you send a new request that includes the result. The vocabulary:

- **message**: one entry in the `messages` list, with a `role` (`user` or `assistant`) and `content`.
- **content block**: content is a list of blocks. The ones you need are `text`, `tool_use` and `tool_result`.
- **`tool_use` block** (from Claude): has an `id`, a `name` and an `input` object that matches the tool's `input_schema`.
- **`tool_result` block** (from you): has a `tool_use_id` that matches the `id`, and `content`. Set `is_error: true` when the tool failed.
- **`stop_reason`**: why the reply ended. `tool_use` means Claude is waiting for you; `end_turn` means it is done.
- **turn**: one request and its response.

The rules for the next request are exact ([handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)):

1. Keep the earlier messages and add Claude's response content, unchanged, as an `assistant` message.
2. Add **one** `user` message holding a `tool_result` for **every** `tool_use`, even when the tool failed.
3. `tool_result` blocks come first in that message; any text comes after them. Nothing sits between the assistant message and the results.
4. Send the same `tools` again, and repeat while `stop_reason` is `tool_use`.

The M1.2 Lab 1 reference loop (`lessons/m1_2/reference/coc_tools/loop.py`) is these four rules plus two caps. Read it with this map beside it:

| In `run_agent` | Rule or purpose |
|---|---|
| `messages.append({"role": "assistant", "content": resp.content})` | rule 1: replay Claude's content unchanged |
| `uses = [b for b in resp.content if ... "tool_use"]` | find every call in this turn |
| `results = [_run_tool(...) for b in uses]` | run all of them; each failure becomes an `is_error` result |
| `messages.append({"role": "user", "content": results})` | rules 2 and 3: one user message, results only |
| `if resp.stop_reason != "tool_use": return` | rule 4 ends the loop when Claude is done |
| `for turn in range(1, max_turns + 1)` and `consecutive_errors` | the turn cap and the error cap that stop a runaway |

What breaks if you misunderstand this: a missing or misplaced result gives a 400 error ("tool_use ids were found without tool_result blocks immediately after"), and a loop with no cap can run until your budget does.

**So what:** each rule is a review checkpoint for the loop Claude Code writes for you.

### Worked example

The first transcript in `data/transcripts.json`, `ok_single`, annotated:

```text
[0] user       "Where is order ORD-10001?"
[1] assistant  text "I will look that up."
               tool_use id=toolu_01 name=orders_get input={"order_id": "ORD-10001"}      <- stop_reason tool_use
[2] user       tool_result tool_use_id=toolu_01 content={"status":"delivered","total":49.99}
[3] assistant  text "ORD-10001 was delivered. The total was 49.99."                      <- stop_reason end_turn
```

There are two model turns (two requests): the first request held message 0 and got message 1; the second held messages 0 to 2 and got message 3. The tool ran once, in your code, between them. In a parallel case, message 1 would hold two `tool_use` blocks and message 2 would hold two `tool_result` blocks in the same user message.

### Micro-exercise 1.2a (trace by hand, 30 min)

Open `data/transcripts.json` and read `ok_error_then_recovery` and the four `bad_*` transcripts. Answer:

1. In `ok_error_then_recovery`, how many requests were sent to the model, and why did the first tool call fail?
2. What did the second `orders_get` call change, and where did the model get the idea?
3. For each `bad_*` transcript, which numbered rule above does it break?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Micro-exercise 1.2b (code, 60 min)

Create `transcript.py` and make `test_cu2_transcript.py` pass (17 cases).

```text
tool_uses(message) -> list of tool_use blocks         only for assistant messages, in order
check_transcript(messages) -> list[str]               problems; empty means the shape is right
    for each assistant message with tool_use blocks, the very next message must exist, be a user
    message, hold a tool_result for every id, hold no result for an unknown id, and have no block
    ahead of the first tool_result. Each problem names the message number and the id.
pair_calls(messages) -> list of {name, input, content, is_error}    in call order, matched by id not position;
                                                                    raises ValueError for an unmatched call
```

A message's `content` may be a plain string; treat it as one text block.

**Review (one line each):** the test that would catch matching results by position. The case the tests do not cover (for example a tool_result whose `content` is a list of blocks, or a thinking block in the assistant turn).

---

## CU-1.3 — Accuracy, precision, recall, confusion matrices and golden sets (2h)

**Pack:** `test_cu3_metrics.py` (your file: `metrics.py`). **Objective:** `cLO-1.3`. **Supports:** M1.1 Lab 3 and HW-1.1, M1.4 Lab 4 and 5 and HW-1.4.

### Concept

A **labelled set** pairs each input with the answer you expect. You run the system, record what it **got**, and compare. Everything below is counting.

- **Accuracy**: correct answers divided by all answers. Simple, and misleading when one label is common.
- **Confusion matrix**: a table with one row per expected label and one column per label the system gave. The diagonal holds the correct cases; every cell off the diagonal is a specific mistake ("expected EXCHANGE_ONLY, got REFUND_ELIGIBLE"). It tells you the direction of your errors, which accuracy cannot.
- **Precision** for a label: of the cases the system *called* that label, how many were right. It answers "when it says yes, can I believe it?"
- **Recall** for a label: of the cases that *really are* that label, how many did it find. It answers "does it miss any?"
- **Zero denominators**: if a label is never predicted, precision is 0/0. Pick a rule (report 0.0) and state it.

Retrieval has the same two numbers, over chunk ids instead of labels. **Context precision** is the share of retrieved chunks that were relevant. **Context recall** is the share of relevant chunks that were retrieved. M1.4 Lab 4 uses distinct ids and skips items with no relevant ids.

A **golden set** is a labelled set you trust and hold steady, used to compare versions of a system. It needs a spread of kinds (M1.4 uses `happy`, `edge`, `adversarial` and `multi_hop`), because a set of only easy cases passes everything. An adversarial item is one the system should refuse, so it has no relevant ids and is left out of precision and recall. A **held-out** slice is never used while you tune; it tells you whether your gains are real.

What breaks if you misunderstand this: you ship a version with 90 percent accuracy that never finds the rare case that matters, or you tune against the same items you report.

**So what:** read the matrix, not just the headline number, and never score on what you tuned on.

### Worked example

Ten support tickets. `E` means ESCALATE, `H` means HANDLE.

| Ticket | Expected | Got | | Ticket | Expected | Got |
|---|---|---|---|---|---|---|
| T1 | E | E | | T6 | H | E |
| T2 | E | E | | T7 | H | H |
| T3 | E | H | | T8 | H | H |
| T4 | E | E | | T9 | H | E |
| T5 | H | H | | T10 | H | H |

- Correct: T1, T2, T4, T5, T7, T8, T10 = 7 of 10, so accuracy is 0.7.
- Confusion matrix (rows expected, columns got):

| expected \ got | E | H |
|---|---|---|
| E | 3 | 1 |
| H | 2 | 4 |

- For `E`: it called E five times (T1, T2, T4, T6, T9) and three were right, so precision is 3/5 = 0.6. Four tickets really are E and three were found, so recall is 3/4 = 0.75.
- Reading it: the system over-escalates (two handled tickets were sent up) and misses one real escalation. Which of the two costs more is a business question, not a math one.

Retrieval example: relevant chunks are `{r1, r2}`; the system retrieves `[r1, x, y]`. One of three retrieved is relevant (precision 1/3); one of two relevant was found (recall 1/2).

### Micro-exercise 1.3a (by hand, 30 min)

`data/mini_returns.jsonl` has 12 rows with `expected` and `got`. Read it and compute, on paper:

1. Accuracy.
2. The 3 by 3 confusion matrix (labels `REFUND_ELIGIBLE`, `EXCHANGE_ONLY`, `INSUFFICIENT_INFO`).
3. Precision and recall for `EXCHANGE_ONLY`.
4. In `data/mini_golden.jsonl`, the mean context precision and mean context recall, skipping the adversarial item.

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Micro-exercise 1.3b (code, 60 min)

Create `metrics.py` and make `test_cu3_metrics.py` pass (19 cases).

```text
accuracy(rows) -> float                 rows are dicts with expected and got; 0.0 for no rows; ignore any "correct" field
confusion_matrix(rows, labels=None)     {expected: {got: count}}; every label appears as a row and a column,
                                        zeros included, so a label seen only as "got" still has a row
precision_recall(rows, label)           (precision, recall); a zero denominator gives 0.0
retrieval_scores(retrieved, relevant)   (precision, recall) over distinct ids; ValueError when relevant is empty
mean_retrieval(items)                   mean of each over items that have relevant_ids; (0.0, 0.0) if none
kind_counts(items)                      {kind: count}
```

This is the same shape as `confusion_matrix` in M1.1 Lab 3 and `context_precision` and `context_recall` in M1.4 Lab 4, at toy size.

**Review (one line each):** which test shows that accuracy can look fine while a label is never found? What would `mean_retrieval` do to the score if it counted the adversarial item as a zero?

---

## CU-1.4 — Vectors, cosine similarity, chunking and top-k (2.5h)

**Pack:** `test_cu4_vectors.py` (your file: `vec.py`; uses the provided `toy_embed.py` and `pipeline_given.py`). **Objective:** `cLO-1.4`. **Supports:** M1.3 Labs 1 to 3, M1.4 Lab 1.

### Concept

An **embedding** turns text into a list of numbers (a **vector**) so that texts with similar meaning end up pointing the same way. You do not need to know how a model produces it. You need three operations on vectors:

- **Dot product**: multiply matching entries and add. `[1, 2, 3]` dot `[4, 5, 6]` is 4 + 10 + 18 = 32.
- **Norm** (length): the square root of the dot product of a vector with itself. The norm of `[3, 4]` is 5.
- **Cosine similarity**: dot product divided by the product of the two norms. It is 1 for the same direction, 0 for perpendicular, -1 for opposite, and it ignores length, so `[3, 4]` and `[6, 8]` score exactly 1.

A zero vector has no direction, so cosine is undefined and your function should raise an error instead of returning a number.

Retrieval works on **chunks**, pieces of documents small enough to be about one thing. **Structure-aware** chunking cuts at headings. **Fixed-size** chunking cuts every N characters, and **overlap** repeats the last few characters at the start of the next chunk so a sentence cut at a boundary still appears whole somewhere. Too large a chunk mixes topics; too small a chunk loses its qualifier ("30 days" without "from purchase").

**Top-k** means: score every chunk against the query, sort by score, keep the best k. Break ties in a fixed way (by id) so results do not change between runs. Scores measure resemblance, not correctness: a chunk can be confidently wrong.

Anthropic does not offer an embedding model; its documentation names Voyage AI as one provider and notes that Voyage embeddings are normalised, so cosine and dot product agree for them ([embeddings](https://platform.claude.com/docs/en/build-with-claude/embeddings)). That equivalence holds only for normalised vectors, which is why the `[3, 4]` test exists. The pack's `toy_embed.py` is a stand-in that hashes words into a 128-slot vector so everything runs offline. It is not a real embedding model, and its scores say nothing about how a real one would behave.

**So what:** cosine plus top-k is a ranking by resemblance; chunking decides what can be found at all.

### Worked example

Query `q = [1, 1, 0]`. Candidates: `a = [2, 2, 0]`, `b = [1, 0, 1]`, `c = [0, 1, 0]`.

| Candidate | Dot with q | Norms | Cosine |
|---|---|---|---|
| a | 4 | sqrt(2) * sqrt(8) = 4 | 1.0 |
| b | 1 | sqrt(2) * sqrt(2) = 2 | 0.5 |
| c | 1 | sqrt(2) * 1 | 0.707 |

Top-2 is `a` (1.0), then `c` (0.707). `b` loses even though it shares an entry with `q`. Note that `a` has twice `q`'s length and still wins outright.

Windows: text `0123456789`, size 5, overlap 2. Each window starts `size - overlap` = 3 after the last: starts 0, 3, 6 give `01234`, `34567`, `6789`. The window at 6 reaches the end of the text, so the loop stops there.

Sections: for the text

```text
# Guide
Intro.

## A
Alpha text.

## B
Beta text.
```

splitting on `## ` gives `("", "Intro.")`, `("A", "Alpha text.")`, `("B", "Beta text.")`. The `# Guide` title line is dropped.

### Micro-exercise 1.4a (by hand, 30 min)

1. Cosine of `[1, 2]` and `[2, 4]`; of `[1, 0]` and `[1, 1]`; of `[3, 0]` and `[0, 5]`.
2. With query `[0, 1]` and items `x = [1, 1]`, `y = [0, 4]`, `z = [-1, 0]`, list the top-2 with scores.
3. Windows of `abcdefghij` with size 6 and overlap 2: list them.

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Micro-exercise 1.4b (code, 75 min)

Create `vec.py` and make `test_cu4_vectors.py` pass (19 cases).

```text
dot(a, b), norm(a)                      ValueError on mismatched lengths (dot)
cosine(a, b)                            ValueError on a zero vector or mismatched lengths
top_k(query_vec, items, k)              items are (id, vec) pairs; returns (id, score) best first, ties by id, at most k; ValueError if k is negative or not an int
split_sections(text)                    [(heading, body)] on "## " headings; text before the first heading has heading "";
                                        drop "# " title lines; strip bodies; omit empty bodies
windows(text, size, overlap)            fixed-size windows; start advances size - overlap; stop once a window reaches the
                                        end; ValueError unless 0 <= overlap < size
```

The last two tests run the provided pipeline over the three-file corpus in `data/mini_corpus/`, the final one with your own `cosine` and `top_k`. Read them: they show a paraphrase ("get my money back") finding the returns section with no shared keyword that matters.

**Review (one line each):** what does `top_k` do when k is larger than the list? Where would `windows` cut a sentence, and what does overlap do about it? What can the toy embedder not tell you about a real one?

---

## CU-1.5 — Reading a RAG pipeline end to end (1.5h)

**Pack:** `test_cu5_assemble.py` (your file: `tinyrag.py`; uses the provided `pipeline_given.py`). **Objective:** `cLO-1.5`. **Supports:** M1.3 Lab 3, all of M1.4, PP-1.

### Concept

**RAG** (retrieval-augmented generation) means: look up relevant text first, show it to the model, and ask it to answer from that text only. Every RAG system has the same seven stages. The names below are the ones the Core lessons use; the right column is where each stage lives in PP-1. PP-1's `SPEC.md` section 3 lists these modules and their contracts. Do not open `reference/` in the PP-1 folder before you submit; the contract table is enough to find your way.

| # | Stage | What goes in, what comes out | PP-1 module (from `SPEC.md`) |
|---|---|---|---|
| 1 | **Ingest** | A folder of files in several formats becomes plain text keyed by file name | `documents` |
| 2 | **Chunk** | Each document becomes chunks with source, section and a stable id | `chunking` |
| 3 | **Embed** | Each chunk's text becomes a vector (through an injected `embed_fn`) | `index` calls `embed_fn` |
| 4 | **Store** | Chunks and vectors are kept, saved and reloaded, and stale sources are detected | `index` |
| 5 | **Retrieve** | A question becomes a ranked list of chunks (keyword and vector rankings fused, then re-ranked) | `retrieval` |
| 6 | **Assemble** | The chosen chunks and the question become a prompt, with labels the model can cite | `answering` |
| 7 | **Generate and cite** | The model answers; the answer is validated, its citations checked, and it is refused or escalated when unsupported | `answering`, `validation`, and the pre-generation refusal gate described in `SPEC.md` section 2 |

Around the pipeline sit the pieces that make it a service: `config` (settings from the environment), `llm` (a thin Claude wrapper that tests replace with a fake), `budget` (a spend cap checked before each model call), `evalgate` (scores against a golden set and fails the build under a threshold) and `gateway` and `app` (the web layer).

Three habits for reading any RAG codebase:

1. **Follow one question through.** Start at the entry point and track the data shape after each stage: a dict of files, then a list of chunks, then a list of vectors, then a list of hits, then a prompt string, then an answer object.
2. **Find the seams.** Anything the tests replace with a fake (`embed_fn`, `generate_fn`, the `llm` object) is a seam. Seams tell you what the authors consider the boundaries.
3. **Ask what each stage can lose.** Ingest can drop a file. Chunking can cut a qualifier. Retrieval can miss the paragraph. Assembly can drop the label citations hang on. Generation can invent a citation. A failure in a late stage is often caused in an early one.

What breaks if you misunderstand this: you fix the prompt when the chunker is at fault, because the answer is where the symptom shows up.

**So what:** know the seven stages and what shape each hands to the next.

### Worked example

`pipeline_given.py` implements stages 1 to 5 in about 60 lines. Run this from the pack folder to see each handoff:

```python
import os
from pipeline_given import ingest, build_index, retrieve
from toy_embed import toy_embed

docs = ingest(os.path.join("data", "mini_corpus"))          # stage 1: {"payment.md": "...", ...}
index = build_index(docs, toy_embed)                         # stages 2 to 4: [{"chunk": {...}, "vec": [...]}, ...]
hits = retrieve(index, "Can I split a big order?", toy_embed, k=2)   # stage 5: [{"source", "section", "text", "score"}]
for h in hits:
    print(h["source"], "|", h["section"], "|", h["score"])
```

Print `len(docs)`, `len(index)` and the first chunk. You should see three documents and six chunks (two sections each). Then look at the `score` values: they measure resemblance under the toy embedder, not whether the chunk answers the question.

### Micro-exercise 1.5a (read, 20 min)

1. Which stage turned `"payment.md"` into two separate chunks, and what field records which part of the file each came from?
2. If `retrieve` returned the wrong section, name two earlier stages that could be at fault.
3. In `build_index`, the text that gets embedded is `section + ". " + text`, not just `text`. Why might that help?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Micro-exercise 1.5b (code, 45 min)

Create `tinyrag.py` with stages 6 and the cite check from stage 7, and make `test_cu5_assemble.py` pass (10 cases).

```text
assemble(question, hits) -> str          hits are dicts with source, section, text. Label each chunk
                                         "[source: <source> § <section>]" followed by its text. The prompt tells the model to
                                         answer ONLY from the context and to say "I don't have that information." otherwise,
                                         shows context first, and ends with "QUESTION: <question>".
check_citations(answer, hits) -> {"cited": [(source, section), ...], "unknown": [...]}
                                         find every "[source: X § Y]" in the answer, in order, each once;
                                         "unknown" lists the ones no hit has
```

The last test chains the whole pipeline with a scripted model reply. No model is called.

**Review (one line each):** why does `unknown` matter more than `cited`? What can `check_citations` not tell you about a cited, shown source (hint: whether the claim is supported)?

---

## CU-1.6 — Reading error traces and refusals (1.5h)

**Pack:** `test_cu6_diagnose.py` (your file: `diagnose.py`). **Objective:** `cLO-1.6`. **Supports:** M1.2 Lab 3, M1.4 Labs 3 and 4, PP-1 requirement "refuses or escalates".

### Concept

When an answer is wrong, the fix depends on which layer failed. Treat it as a short decision list: read the trace from the outside in and stop at the first thing that explains the failure.

| Order | Question | If yes, it is a... | What it looks like |
|---|---|---|---|
| 1 | Was the answer actually fine? | not a failure | Grader or human says correct |
| 2 | Did the reply end with `stop_reason: "refusal"`? | **model refusal** | A 200 response, billed, output may not match your schema |
| 3 | Did it end with `max_tokens`? | **truncation** | Output cut mid-sentence or mid-JSON; raise the limit or shorten the task |
| 4 | Did a tool return an error? | **tool failure** | A `tool_result` with `is_error: true`: bad argument, timeout, unknown tool |
| 5 | Was the needed evidence missing from the retrieved chunks? | **retrieval failure** | The right chunk is in the corpus but not in the list shown to the model |
| 6 | Was only part of the evidence retrieved? | **retrieval partial** | A multi-source question got one source |
| 7 | None of the above | **prompt (generation) failure** | The model had what it needed (or needed nothing) and still got it wrong |

The `stop_reason` values and how to handle them are documented on the [handling stop reasons](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons) page. The refusal and `max_tokens` behaviours for structured output are in the "Invalid outputs" section of the [structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) page.

Three details that cause confusion:

- **Three different "refusals".** The model can refuse (`stop_reason: "refusal"`). Your own gate can refuse before calling the model, because nothing relevant was retrieved (PP-1 status `refused`). And a correct, well-grounded "I don't have that information" answer is a success, not a failure. Say which you mean.
- **An unanswerable question that got an answer** is a prompt failure, not a retrieval failure: there was no evidence to miss, and the model should have declined.
- **Order matters.** A cut-off reply may also have a wrong chunk list; fix the cut-off first, then look again. Retrieval is checked before the prompt because changing the prompt cannot recover evidence that was never shown.

The fix follows the layer: truncation, raise `max_tokens`. Tool failure, fix the tool, its argument description or its error message. Retrieval, change chunking, `k`, hybrid search or the query. Prompt, tighten the grounding instruction, require citations, add a check.

**So what:** name the layer before you change anything.

### Worked example

A trace record (the same shape as `data/traces.json`):

```json
{"id": "w1", "question": "Do you ship to Mars?", "expected_ids": [], "retrieved_ids": ["shipping#0"],
 "stop_reason": "end_turn", "tool_errors": [], "answer_ok": false, "cited_ids": ["shipping#0"]}
```

Walk the table. The answer was not fine. No refusal, no truncation, no tool error. Expected evidence is empty, so there was nothing to fail to retrieve. The answer cited an unrelated shipping chunk instead of declining: a prompt (generation) failure. The fix is in the grounding instruction and in a score threshold that refuses weak matches, not in the retriever.

### Micro-exercise 1.6a (by hand, 20 min)

Read the nine records in `data/traces.json`. For each, write its class from the table, then open the key.

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Micro-exercise 1.6b (code, 45 min)

Create `diagnose.py` and make `test_cu6_diagnose.py` pass (14 cases).

```text
classify_failure(rec) -> str   one of ok, model_refusal, truncated, tool_failure, retrieval_failure,
                               retrieval_partial, prompt_failure. Apply the table above in order; first match wins.
tally(records) -> dict         {class: count}
```

**Review (one line each):** which test shows that order matters? Which class would you most want a person to double-check, and why?

---

## Hint ladder for the Core labs

Three levels for each lab. Try the lab and its tests first. Open one level at a time, and only when you have spent a real attempt on the previous one. Level 1 is a nudge, level 2 points at the place to look, level 3 describes the approach without writing it for you. None of them replaces the Core work: you still direct Claude Code, run the tests, and write your own review log.

Where a hint says "tell Claude Code", it means put that into your spec or plan, then check the plan before approving.

### M1.1 — Prompting and structured output

**Lab 1: the ladder, five prompt builders**
1. Nudge: the tests judge prompt *structure*, so read each rung's description as a checklist of things the string must contain.
2. Pointer: rung 3 is the first with tags. Check how many times the customer message appears and where. Rung 4 must not copy any example from `data/returns_30.jsonl`.
3. Near-answer: build each rung on the one before it, so r4 is r3 plus examples and r5 is r4 plus a reasoning instruction ending in a `Final: <LABEL>` line. Examples need all three labels. Do not ask for reasoning inside special tags, and do not end the prompt with a pre-filled assistant turn.

**Lab 2: structured output and the retry loop**
1. Nudge: `validate` is the CU-1.1 validator for one fixed schema, and every rejection reason in the spec is one `raise`.
2. Pointer: `classify_with_retry` calls the injected function, validates, and on failure builds a new prompt that contains the previous error text. Zero retries means exactly one call.
3. Near-answer: loop over `range(max_retries + 1)`; on a `ValidationFailure`, remember the message and pass it to `build_prompt` as `error`; after the loop, raise. Treat whitespace-only `reason` as empty. For the live part B, a forced `tool_choice` is a documented 400 on Sonnet 5.5 (see M1.1 Sources), so use `auto` plus a prompt that says to call the tool, and count a reply with no tool call as a failure.

**Lab 3: the harness core (`evalkit`)**
1. Nudge: this is CU-1.3 with a few extra rules; your `confusion_matrix` and `accuracy` are nearly the same.
2. Pointer: `extract_label` needs the *last* standalone label, so a label inside a longer token must not count. `run_eval` must check `len(dataset) * len(variants)` against `max_calls` before the first call.
3. Near-answer: for `extract_label`, find every match of a label with word-boundary checks (a regular expression with lookarounds or a split on non-label characters), take the last, else return `UNPARSEABLE`. `win_loss` joins the two row lists by `id`, not by position, then counts where only A is correct, only B is correct, and ties.

**Lab 4: registry, regression gate, judge, harness CLI**
1. Nudge: `regressions` and `gate` are small set operations on ids; the registry is a dict of dicts.
2. Pointer: `regressions(old, new)` returns ids that were correct before and wrong now. `gate` returns reasons (an empty list means ship), one for the accuracy floor and one for too many regressions. Compare versions as numbers so `10` sorts above `9`.
3. Near-answer: build `{id: correct}` for old and new, intersect the keys, and keep the ids where old is true and new is false, sorted. For the CLI, compute the planned call count first, refuse if it exceeds `--max-calls`, and return a non-zero exit when `gate` returns any reason. In `judge_reason`, search the reply for a number, convert it, and raise `ValueError` if none is found or it falls outside 0 to 1.

**Lab 5: headless runtime**
1. Nudge: `parse_headless_result` is validation again: four ways to raise, one way to succeed.
2. Pointer: the cost field is optional, so `cost_usd` is `None` when `total_cost_usd` is absent. A missing `structured_output` is an error, not an empty result.
3. Near-answer: `json.loads` inside a try, check it is a dict, check `structured_output` is present and a dict, read `total_cost_usd` with `.get`. In the script, read the key from the environment and never print it; `--bare` needs `ANTHROPIC_API_KEY` (M1.1 Sources); leave out `--bare` to use your Claude Code login.

### M1.2 — Tool use

**Lab 1: the loop**
1. Nudge: read CU-1.2 and the map table. The four rules are the whole design.
2. Pointer: two usual mistakes, both named by the tests: one user message per result, and an assistant message rebuilt from text only. Add Claude's `content` as returned.
3. Near-answer: `for turn in range(1, max_turns + 1)`: call the model; if `stop_reason` is not `tool_use`, return; append the assistant content; run each `tool_use` block inside a try that turns an exception, an unknown name or bad arguments into an `is_error` result; append one user message with all results; count consecutive turns with an error and stop at the cap; a clean turn resets the count.

**Lab 2: tool definitions**
1. Nudge: the tests are a floor. Write each description as if the model has never heard of your company.
2. Pointer: each description needs what it does, when to use it, and what it does not do, at least three sentences. Every parameter needs a description, and `input_examples` must validate against the schema (use your CU-1.1 validator to check).
3. Near-answer: for `refunds_issue`, say in its description that it writes money, must only follow `refunds_check`, and must never run unless the customer confirmed. Namespace the names (`orders_get`, not `get`). Give `response_format` an `enum` of `concise` and `detailed` and mark it optional.

**Lab 3: errors and `tool_choice`**
1. Nudge: `error_result` is a tiny constructor with one guard clause (the message must be specific).
2. Pointer: `check_tool_choice` validates four types, requires a name for `tool`, and rejects `any` and `tool` on the models listed in the spec and when thinking is enabled. The list comes from the define-tools page; do not add names that are not on it.
3. Near-answer: keep the rejecting models in one frozenset, check type membership first, then the name rule, then the model and thinking rules. `serial(tool_choice)` returns a copy of the choice (default type `auto`) with `disable_parallel_tool_use` set to true. Wire `error_result` into every error path in the loop and call the check before the first model call.

**Lab 4: domain functions and the SDK server**
1. Nudge: the domain code is plain Python over a dict of two orders; no model is involved.
2. Pointer: `refunds_issue` has four refusals (not confirmed, bad amount, undelivered order, malformed id) and one idempotency rule (a repeated key returns the original record). Error messages should teach the `ORD-` format.
3. Near-answer: store issued refunds in `LEDGER` keyed by `idempotency_key`. Check the key first and return the stored record. Then check `confirmed`, the order's state and the amount against the total, then write. In the SDK server, list only the two read tools in `ALLOWED_TOOLS`, so the write prompts you.

**Lab 5: tool eval harness**
1. Nudge: `grade` is three checks combined with `and`, and a check per tool name.
2. Pointer: `load_tasks` must reject a task with no verifiable expectation. `split_tasks` needs a fixed seed and no overlap. `final_contains` ignores case and extra whitespace.
3. Near-answer: normalise both texts with `" ".join(text.lower().split())`. For the split, sort by id, shuffle with `random.Random(seed)`, and cut at the holdout fraction.

**Lab 6: approval gate and CLI**
1. Nudge: a guard the model can satisfy by passing an argument is not a guard.
2. Pointer: the decision must come from `approve`, a callable your code owns. With `approve` unset the write must fail closed. Tools not in `requires_approval` never reach it.
3. Near-answer: inside `_run_tool`, before calling the function, test `name in requires_approval`. If `approve is None or not approve(name, input)`, return an `is_error` result saying the user did not approve, with a hint to ask the user. In `main`, return 2 before any call when the key is unset.

### M1.3 — Retrieval fundamentals

**Lab 1: similarity**
1. Nudge: do CU-1.4 first; this lab is `cosine` and `top_k` with a third function.
2. Pointer: dot product is not cosine unless vectors are normalised. The `[3, 4]` and `[6, 8]` test checks that you divided by both lengths.
3. Near-answer: `keyword_score` lowercases both texts, takes the word-token sets, and returns the size of the intersection. `top_k` sorts on `(-score, id)`.

**Lab 2: structure-aware chunker**
1. Nudge: start with the case where nothing is long: one chunk per `##` section.
2. Pointer: offsets (`start`) are measured in the original document. Compute them before you strip whitespace, or they drift.
3. Near-answer: walk the text line by line while tracking a running character position; for a section that exceeds `max_chars`, split at sentence ends, pack sentences into a piece until the next would overflow, and start the next piece with the last `overlap` characters, cut at a word edge. Assert each piece is at most `max_chars`.

**Lab 3: pipeline and refusal path**
1. Nudge: `Index.build` is CU-1.5 stages 2 to 4; `answer` is stages 5 to 7 with a gate in front.
2. Pointer: embed `"<section>. <text>"`. Store a content hash per source so `stale_sources` can compare. The refusal must happen before `generate_fn` is called and must return no sources.
3. Near-answer: `answer` calls `retrieve`, and if the best score is below `min_score` (or there are no hits) returns `Answer("I don't have that information.", [], True)` without calling the generator. Otherwise it builds the prompt with a `[source: <file> § <section>]` label per chunk (your CU-1.5 `assemble`), calls `generate_fn`, and returns the sources used.

**Lab 4: search tools**
1. Nudge: three small functions and one dangerous idea, a path that leaves `root`.
2. Pointer: compare *resolved* paths, not string prefixes, or `root-evil/` passes as inside `root`. A missing file's error should list the files that exist.
3. Near-answer: resolve `root / path`, then check that the resolved root is the same as or a parent of the result. Reject absolute paths and `..` segments by the same check. For `search_files`, compile the pattern in a try and turn `re.error` into a `ToolError` that says the pattern is invalid and how to fix it.

**Lab 5: architecture decision record**
1. Nudge: for each scenario, find the single number in its limits that rules out the options you reject.
2. Pointer: a scenario with 40,000 documents and 30 queries per second cannot put the whole corpus in context. Do the arithmetic with the stipulated prices and write it into the `Cost and latency:` line.
3. Near-answer: for each scenario write the three-line shape (`Chosen:`, two `Rejected:` lines each with "because", the cost line). Avoid choosing the same architecture four times; scenario B needs a reason tied to its latency and cost limits, and your closing `Review risks:` line should name one number you did not measure.

### M1.4 — Advanced and agentic RAG and evaluation

**Lab 1: hybrid search and re-ranking**
1. Nudge: three ranking functions, and RRF uses only ranks, never the raw scores.
2. Pointer: for each ranking, a document at rank r contributes `1 / (k + r)` with `r` starting at 1 and `k` at 60. Tokenise so `SKU-44821` stays one token.
3. Near-answer: for BM25, compute inverse document frequency per query term, then the saturating term-frequency part with `k1` and `b`, summing over query terms; skip zero scores. Check the tests for which IDF form they accept. For `rrf`, add contributions in a dict keyed by id, sort by `(-score, id)`. `rerank` is a stable sort by score descending.

**Lab 2: query transforms and contextualiser**
1. Nudge: all four functions are "build a prompt, call the injected `llm`, clean the reply."
2. Pointer: in `contextualize`, the whole document goes first inside `<document>` tags and the chunk comes after, so that the long shared prefix is identical across chunks.
3. Near-answer: `rewrite_query` returns the first non-empty line of the reply or the original question; `hyde_document` returns the stripped reply or the question; `contextualize` returns `context + "\n\n" + chunk`; `contextualize_all` is a list comprehension over chunks.

**Lab 3: agentic RAG with citation check**
1. Nudge: this reuses the M1.2 loop and the M1.3 search tools; you are adding a tool, a budget and a checker.
2. Pointer: never send a forced `tool_choice` (it can return a 400 on Sonnet 5.5). When the search budget is gone the tool returns an error that says so and what to do instead.
3. Near-answer: `unsupported_claims` walks the answer's text blocks. Ignore blocks of fewer than four words. A block is unsupported when it has no citation, the citation index is outside the result list, or the cited text differs from the cited slice of that result. Return the block's text for each.

**Lab 4: RAG metrics, harness and diagnosis**
1. Nudge: precision and recall are CU-1.3's retrieval scores over distinct ids; faithfulness is a supported share.
2. Pointer: items with no relevant ids still count toward faithfulness and relevancy but not toward precision and recall. Divide by the number of items that count, not by the size of the golden set.
3. Near-answer: in `evaluate`, collect per-item lists for each metric, append precision and recall only when `relevant_ids` is non-empty, and average each list. `diagnose` returns one `Finding` per metric below the threshold, layer `retrieval` for the two context metrics and `generation` for the others; the low-recall fix must say to raise `k`, use hybrid search or rewrite the query, and not to change the generation prompt.

**Lab 5: golden-set tooling and gate**
1. Nudge: `load_golden` raises with the item id in the message; build every error message from the id.
2. Pointer: `split_heldout` must be deterministic, stratified by `kind`, with at least one held-out item per kind. Shuffling everything ignores kind and can leave a kind out.
3. Near-answer: group items by kind, sort each group by id, shuffle with `random.Random(seed)`, take `max(1, round(frac * len(group)))` from each group for held-out. `gate` returns a message for a metric missing from the scores, a metric below its minimum, or a metric more than `max_drop` below its baseline.

### PP-1 — the first three requirements

Use the requirement table in the PP-1 README. Read `acceptance/conftest.py` and one test file first, and ask Claude Code to explain what each test protects before it builds anything (the README's own Catch-up advice). Build one module at a time and run its test after each.

**Requirement 1: ingest pipeline (chunk, embed, store) over a multi-format corpus (`test_ingest.py`)**
1. Nudge: the corpus has `.md`, `.txt`, `.html` and `.csv` files. Decide first what each format becomes: markdown-shaped text.
2. Pointer: `SPEC.md` section 2 behaviour 1 lists the rules (skip other files and report them, strip scripts and styles, one CSV row is one section, optional front matter becomes chunk metadata). The `documents`, `chunking` and `index` rows of the section 3 table give the signatures.
3. Near-answer: build in the order of CU-1.5: `load_documents` returns names and text plus a skipped list; `chunk_markdown` adds a stable `chunk_id` and metadata (front matter `id` falls back to the file name); `Index.build` embeds `"<section>. <text>"` through the injected `embed_fn`, and `save` and `load` write the chunks and vectors as JSON.

**Requirement 2: hybrid retrieval with re-ranking; citations on every answer (`test_retrieval.py`, `test_answering.py`)**
1. Nudge: build retrieval and answering as separate modules; retrieval returns ranked hits, answering turns them into a cited answer.
2. Pointer: `bm25_rank` and `rrf` are M1.4 Lab 1 over chunk ids; the dense ranking is the cosine top-k from M1.3. Each hit carries a re-rank score and a `relevance` value. The prompt shows chunk ids so citations can be checked against them.
3. Near-answer: fuse the two rankings with `rrf`, re-rank the candidate pool through an injectable function, and keep the best few. In answering, show the model each chunk with its id, title, effective date and status; require JSON output; validate that every cited id was one of those shown, that a non-refused answer cites at least one, and that any figure in the answer appears in a cited chunk.

**Requirement 3: refuses or escalates when context is insufficient (`test_answering.py`, `test_refusal_gate.py`)**
1. Nudge: the refusal decision must not depend on the model. It happens before any model call.
2. Pointer: `SPEC.md` section 2 behaviours 3, 5 and 6 list the refuse, validate and repair rules; section 4 gives the response shapes (`answered`, `refused`, `escalated`). Keep CU-1.6's three meanings of "refusal" straight: a gate refusal is `refused`; a model refusal or a failed repair becomes `escalated`.
3. Near-answer: write a pure function from (question, hits, vocabulary, thresholds) to a reason or `None`, and call it before the model. If it returns a reason, return `refused` and make zero model calls (the tests use a fake model that fails if called). After generation, on a validation failure call the model again with the reason, up to the call cap, then return `escalated` with a reason that starts `invalid_model_output`.

---

## Homework help

The Core homework lines already name a Catch-up variant (three-document corpus, the three rungs). These primers feed them: CU-1.3 for the `hw11_confusion.json` file and the context metrics in HW-1.4, CU-1.4 and CU-1.5 for HW-1.3, and CU-1.6 for the two retrieval-failure analyses.

---

## How to know you can move to Core

You can move to the Core lessons for this milestone when all of these are true.

- [ ] You ran every pack test against your own files, and the full pack passes (`LAB_DIR=. python3 -m pytest -q`), or you can explain each failing test.
- [ ] You scored 9 or 10 on the diagnostic when you retook it a day later, without notes.
- [ ] You can answer the five prompts below out loud in under a minute each.
- [ ] You can open any generated tool-use loop and find the four result rules in it.
- [ ] You can look at a confusion matrix and say which direction the errors go.

Prompts:

1. Why does a schema not make an answer true?
2. What is wrong with a loop that sends each tool result as its own user message?
3. A classifier has 95 percent accuracy and never finds the rare label. How would you show it?
4. A paraphrased question finds the right chunk but "30 days" is missing its qualifier. Which stage failed, and what would you change?
5. An unanswerable question gets a fluent, cited answer. Which layer failed, and where is the fix?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

If you cannot tick a box, go back to the primer it names, then start the Core lesson anyway if you are close. The Core labs are built so you can review with the hint ladder open, and reviewing real generated code will teach the rest.

---

## Glossary

| Term | Meaning here |
|---|---|
| Accuracy | Correct answers divided by all answers. |
| Adversarial item | A golden-set question the system should refuse; it has no relevant ids. |
| BM25 | A keyword ranking function that scores documents by term frequency and rarity. M1.4 Lab 1 builds it. |
| Chunk | A piece of a document, small enough to be about one thing, that is embedded and retrieved. |
| Confusion matrix | Counts of expected label by got label; the diagonal is correct. |
| Content block | One element of a message's content: `text`, `tool_use`, `tool_result` and others. |
| Cosine similarity | Dot product divided by the product of the lengths; 1 same direction, 0 unrelated, -1 opposite. |
| Embedding | A vector that represents the meaning of a text. |
| `enum` | A schema keyword that lists the only allowed values. |
| Faithfulness | The share of an answer's claims that its retrieved context supports. |
| Golden set | A trusted labelled set held steady to compare system versions. |
| Held-out | The slice you never tune on, used to check that gains are real. |
| `is_error` | A flag on a `tool_result` that tells Claude the tool failed. |
| Overlap | Characters repeated at the start of the next chunk so boundary text is not lost. |
| Precision | Of the items the system called a label (or retrieved), the share that were right. |
| RAG | Retrieval-augmented generation: retrieve text, show it, answer from it. |
| Recall | Of the items that really are a label (or relevant), the share the system found. |
| Re-ranking | A second, finer scoring of a short candidate list. |
| RRF | Reciprocal rank fusion: merges rankings by adding `1 / (k + rank)`. |
| Schema | A JSON document that describes which values are allowed. |
| Seam | A place where a real dependency can be replaced by a fake in tests. |
| `stop_reason` | Why a reply ended: `end_turn`, `tool_use`, `max_tokens`, `refusal` and others. |
| `tool_result` | A block you send back that holds a tool's output, matched to a `tool_use` by id. |
| `tool_use` | A block in Claude's reply asking you to run a tool, with an id, a name and an input. |
| Top-k | The k highest-scoring items for a query. |
| Validator | Code that checks a value against a schema and reports every disagreement. |

---

## Sources

The Claude facts in this file are taken from the Sources tables of lessons M1.1 to M1.4, which record that those pages were checked on 2026-12-09. They were not re-read for this file. Nothing else in the primers is a Claude-specific claim: the vector, metric and chunking material is arithmetic and general practice, and the pack uses only synthetic data.

| Claim | Official source | Checked |
|---|---|---|
| Tool-use loop rules: add the assistant content unchanged, one user message with a `tool_result` for every `tool_use`, results first, resend `tools`, `is_error`, the 400 for missing results | https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls | 2026-12-09 (via M1.2 Sources) |
| JSON outputs and strict tool use; schema limits; behaviour on refusal and `max_tokens` ("Invalid outputs") | https://platform.claude.com/docs/en/build-with-claude/structured-outputs | 2026-12-09 (via M1.1 Sources) |
| `stop_reason` values and handling | https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons | 2026-12-09 (via M1.1 Sources) |
| Anthropic offers no embedding model; Voyage AI is the documented provider; Voyage embeddings are normalised so cosine and dot product agree | https://platform.claude.com/docs/en/build-with-claude/embeddings | 2026-12-09 (via M1.3 Sources) |
| Forced `tool_choice` is rejected on Sonnet 5.5 (used only in a hint) | https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide | 2026-12-09 (via M1.1 Sources) |
| `--bare` needs `ANTHROPIC_API_KEY` (used only in a hint) | https://code.claude.com/docs/en/headless | 2026-12-09 (via M1.1 Sources) |
| The toy embedder is an offline stand-in modelled on `lessons/m1_3/tests/conftest.py`; its behaviour does not describe a real embedding model | this repository | n/a |

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*

---

*Public edition: the quiz and scenario items, and the autograder that grades them, are given to enrolled learners. They are not in this repository.*
