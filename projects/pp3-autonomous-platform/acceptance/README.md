# PP-3 acceptance pack: what your build must pass

Every test in this folder is one your build must pass. There are 256 of them. One of the 256 skips itself while the practice sets are in use and runs when your instructor supplies the private sets (SPEC section 6). Run the pack with `python3 -m pytest acceptance -q --tb=short`. It is offline and needs no key.

Each test checks behaviour that `SPEC.md` states or an interface it names. Where the spec is silent, the pack is silent: it does not pin exact reply wording, private attribute names or similarity measures. If a test seems to ask for something the spec does not say, write it in your review log and ask your instructor. Do not edit the test.

| File | Tests | Covers (SPEC section) |
|---|---|---|
| `test_orchestration.py` | 36 | Planner, executor, critic, human gate, checkpoints (3, 4, 5) |
| `test_reliability.py` | 23 | Retry, breaker, checkpoint store, fallback (3, 5.6) |
| `test_security.py` | 50 | Input guard, untrusted content, tool scope, output gate (3) |
| `test_governance.py` | 17 | Authority table, audit log, governance documents (3, 9) |
| `test_observability.py` | 12 | Spans, metrics, alerts, dashboard (3, 5.15) |
| `test_cost.py` | 13 | Models, prices, routing, cache, SLO (3) |
| `test_evaluation.py`, `test_eval_sets.py` | 22 | Eval runner, regression gate, golden and held-out sets (3, 6) |
| `test_synthetic_demo.py` | 12 | Synthetic data, chaos drill, the eight-step demo (3, 7) |
| `test_deployment.py` | 14 | Dockerfile, compose, ignore files, model pinning (8) |
| `test_handoff_docs.py` | 20 | Structure of `adr.md`, `defense.md` and `review-log.md` (9) |
| `test_hardening.py` | 37 | Boundaries the spec states: exact limits, the other half of an "and", idempotency, the audit chain |

Instructors also run a larger pack against the reference solution, and a mutation check of it. The extra tests check reference details that the spec does not require, so you do not receive them and do not need to pass them.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
