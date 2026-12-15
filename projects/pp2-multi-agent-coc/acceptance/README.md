# PP-2 acceptance pack: what your build must pass

Every test in this folder is one your build must pass. There are 390 of them. Run the pack with `pytest` from the project folder, or with `LAB_DIR=/path/to/your/project pytest`. It is offline and needs no key.

Each test checks behaviour that `SPEC.md` states or an interface it names. Where the spec is silent, the pack is silent: it does not pin exact reply wording, private attribute names or tuned cap values. If a test seems to ask for something the spec does not say, write it in your review log and ask your instructor. Do not edit the test.

| File | Tests | Covers (SPEC section) |
|---|---|---|
| `test_01_llm_budget_tracing.py` | 11 | Model wrapper, caps, tracing (4.1, 4.2) |
| `test_02_router.py` | 22 | Intent routing and the confidence floor (4.3) |
| `test_03_orders_and_write_gate.py` | 39 | Order tools and the write gate (4.4, 4.5) |
| `test_04_memory.py` | 16 | Memory write policy, read, forget, context budget (4.6) |
| `test_05_kb_and_mcp.py` | 19 | Knowledge base, MCP server and client (4.7) |
| `test_06_agents.py` | 11 | The three workers (4.8) |
| `test_07_planner.py` | 25 | Planner flow, plan validation, caps, memory note (4.8) |
| `test_08_contracts.py` | 6 | Orchestration contracts (5) |
| `test_09_main_and_http.py` | 35 | Settings, HTTP routes, idempotency keys, approvals (4.9) |
| `test_10_deploy_files.py` | 18 | Dockerfile, compose, ignore files (6) |
| `test_11_adr_and_review_log.py` | 6 | Structure of `adr.md` and `review-log.md` (7) |
| `test_12_mutation_hardening.py` | 70 | Boundaries and wiring the spec states, such as exact limits and the other half of an "and" |
| `test_13_topology_adr_and_deploy_text.py` | 8 | The ADR topology section and deploy rules stated in words (6, 7) |
| `test_14_review_fixes.py` | 104 | Threads, non-finite numbers, cumulative refund limits, idempotency keys, hostile input shapes (4.5 to 4.9) |

Instructors also run a larger pack against the reference solution, and a mutation check of it. The extra tests check reference details that the spec does not require, so you do not receive them and do not need to pass them.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
