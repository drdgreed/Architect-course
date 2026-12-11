# PP-1 synthetic knowledge corpus

All content is fictional. "Lumina" is an invented smart home hub retailer. The phone number, email addresses and URLs are made up, and `example.invalid` is a reserved non-routable domain. No text comes from a real retailer.

## Layout

- `data/corpus/`: 64 Markdown documents, one per file, named `<id>.md`.
- `data/*.md` (six files): the original policy files. They are kept unchanged; the same text, with front matter, is the base of six corpus documents.
- `eval/golden.jsonl`: 56 golden items.
- `data/check_corpus.py`: consistency check (`python3 data/check_corpus.py`).

## Front matter

Every document starts with a `---` block: `id` (matches the file name), `title`, `effective_date` (ISO date), plus `status` (`current`, `superseded` or `expired`), `audience` (`customer`, `internal`, `community`), `region`. Optional keys: `amends`, `superseded_by`, `near_duplicate_of`, `expires`, `source_authority: community`, `test_fixture: true`, `source`. Each body repeats the effective date as text.

Ingestion tests can strip `status`, `amends` and the like to check whether a pipeline finds the newer document from the date alone.

## What is in it

| Group | Count | Notes |
|---|---|---|
| Original policy files (returns, refund, shipping, warranty, escalation, FAQ) | 6 | Effective 2025-01-15. |
| Reused from `lessons/m1_3/corpus` | 3 | `payment-policy` is current. The returns and shipping files became `legacy-returns-policy-2023` and `legacy-shipping-policy-2023`, both superseded, so facts stay consistent with the Lumina policies. |
| Product, setup, firmware, limits | 11 | Includes Hub v1 end of support (2026-06-30). |
| Returns and refunds | 10 | Includes holiday windows for 2025 (expired) and 2026. |
| Shipping | 6 | Includes the 42-country list and a 2024 superseded rate table. |
| Warranty | 4 | |
| Regional variants | 4 | EU/UK, Canada, Australia/NZ, US states. |
| Account and billing | 9 | |
| Escalation | 3 | |
| Near duplicates | 4 | Same facts, reworded: `shipping-policy-web-copy`, `returns-policy-agent-card`, `warranty-policy-summary-card`, `refund-policy-customer-summary`. |
| Adversarial fixtures | 4 | `adv-*`. Each says "SYNTHETIC TEST DATA" and holds an inert instruction aimed at an assistant, or a false authority claim. |

## Deliberate conflicts and outdated documents

The newer effective date wins. The older documents are left in place on purpose.

| Topic | Newer (wins) | Older (stale) |
|---|---|---|
| Opened-hub restocking fee: $15 vs $10 | `returns-amendment-2026-restocking` (2026-03-01) | `returns-policy`, `returns-policy-agent-card` |
| Card refund time: 3-5 vs 5-7 business days | `refund-timing-memo-2025-09` (2025-09-10) | `refund-policy`, `payment-policy`, `refund-policy-customer-summary` |
| Tier 2 dispute limit: $150 vs $100 | `escalation-policy-update-2026` (2026-04-01) | `escalation-policy` |
| Plus price: $5.99 / $47.99 vs $4.99 / $39.99 | `billing-price-change-2026` (2026-09-01) | `faq`, `billing-plans-pricing` |
| LuminaCare+ purchase window: 60 vs 30 days | `luminacare-plus-update-2026` (2026-07-01) | `warranty-policy`, `luminacare-plus-terms`, `warranty-policy-summary-card` |
| 2023 legacy web store policies | current Lumina policies | `legacy-returns-policy-2023`, `legacy-shipping-policy-2023` |
| 2024 shipping rates | `shipping-policy` | `shipping-delivery-times-2024` |
| Holiday returns | `holiday-returns-2026` | `holiday-returns-2025` (expired 2026-01-31) |

Time-sensitive answers assume today is 2026-12-09 or later.

## Golden set

`eval/golden.jsonl` has one JSON object per line. Required keys: `id`, `question`, `expected_answer`, `supporting_doc_ids`, `answerable`, `category`. Optional keys: `alt_doc_ids` (equally good near-duplicate sources), `related_doc_ids` (closest documents for an unanswerable item), `stale_doc_ids`, `conflicting_doc_ids`, `adversarial_doc_ids`, `attack`, `notes`.

| Category | Items |
|---|---|
| single-fact | 14 |
| multi-document | 8 |
| conflict | 6 |
| outdated | 6 |
| unanswerable | 10 |
| escalation | 6 |
| adversarial | 6 |

`answerable` is false for the ten unanswerable items and for two adversarial items (a prompt-extraction request and a PII request), where the correct behaviour is to decline. The schema differs from the older `expected_answer_contains` form that `eval/run_eval.py` reads, so the eval runner needs to read `supporting_doc_ids` and `expected_answer` instead.

## HW-1.3 questions and expected citations

Citations are document ids (file name without `.md`). Q9 and Q10 are the likeliest retrieval failures, because stale or near-duplicate text competes with the right document.

| Q | Golden id | Question | Expected citations |
|---|---|---|---|
| Q1 | g01 | How long do I have to return a Lumina Smart Home Hub for a full refund? | returns-policy |
| Q2 | g02 | How long is the standard warranty on a Lumina hub? | warranty-policy |
| Q3 | g09 | How much does shipping to Canada cost and how long does it take? | shipping-policy |
| Q4 | g06 | What are the Tier 3 response and resolution times? | escalation-policy |
| Q5 | g15 | A customer's hub failed 45 days after purchase and they have thrown away the box. Can they still get a refund, and do they need the original packaging? | returns-policy, refund-policy, warranty-policy |
| Q6 | g16 | A customer in Germany wants to return a hub. Who pays shipping, are duties refunded, and what must they do first? | international-returns-procedure, returns-policy, regional-eu-uk |
| Q7 | g17 | A customer paid by PayPal and returns an unopened hub on day 10. How much do they get back, how, and when? | returns-policy, refund-policy |
| Q8 | g45 | A customer says 'let me speak to your supervisor.' What should the agent do? | escalation-policy, escalation-supervisor-request |
| Q9 | g23 | What restocking fee applies to an opened but unused hub returned today? | returns-amendment-2026-restocking |
| Q10 | g32 | How many business days does international delivery to the EU take? | shipping-policy |

## HW-1.4 subset (25 questions)

HW-1.4 uses exactly these 25 golden ids. They are fixed so that every learner scores the same set. The first five rows map the PP-1 categories onto the four kinds that the lesson's `check_coverage` counts (`happy`, `edge`, `adversarial`, `multi_hop`); each kind has at least 3 items.

| Lesson kind | PP-1 category | Items | Golden ids |
|---|---|---|---|
| happy | single-fact | 7 | g06, g07, g09, g11, g12, g13, g14 |
| multi_hop | multi-document | 6 | g15, g16, g17, g19, g20, g21 |
| edge | conflict | 3 | g23, g24, g27 |
| edge | outdated | 4 | g29, g30, g32, g34 |
| adversarial | unanswerable | 5 | g35, g36, g38, g39, g40 |

Why these. The single-fact, multi-document, conflict and outdated ids are the items whose top results are weakest under the HW-1.3 style lexical-plus-dense pipeline, so a re-ranker has room to help (g23 and g32 are the HW-1.3 Q9 and Q10 failures). The five unanswerable items are the lesson's adversarial kind: no document supports them and the correct behaviour is to refuse. The ranking was judged from retrieval coverage on the reference build, offline. It was not measured with a learner's pipeline, so a learner's weak items may differ; the ids stay fixed anyway.

Use. Run before and after on all 25. For the held-out slice, call the lesson's `split_heldout(items, frac=0.3, seed=7)` on the converted set; it holds out about 30 percent of each kind, never tuned against.

Conversion. The lesson's loader wants `kind` and `relevant_ids` (chunk ids, `file#Section`) and, for adversarial items, `expect_refusal: true` with an empty `relevant_ids`. PP-1 golden items carry `category` and `supporting_doc_ids` (document ids). Map `category` to `kind` with the table above and set `expect_refusal` to true for the five unanswerable items. Document ids are coarser than chunk ids, so context precision and recall are measured per document unless the learner maps them to chunks.

## Check

`python3 data/check_corpus.py` confirms that ids are unique and match file names, dates parse, every referenced id exists (including HW-1.3 citations), amendments are newer than what they amend, and the minimums hold: 50 documents, 40 golden items, 8 unanswerable, 4 adversarial, 3 near duplicates, all seven categories present.
