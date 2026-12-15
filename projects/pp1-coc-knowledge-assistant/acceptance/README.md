# PP-1 acceptance pack: what your build must pass

Every test in this folder is one your build must pass. There are 190 of them: 189 pass, and one is a strict expected failure that the project README's refusal-gate section explains. It fails by design, and a pass would be reported as an error. Run the pack with `LAB_DIR=/path/to/your/project python3 -m pytest acceptance`. It is offline and needs no key.

Each test checks behaviour that `SPEC.md` states, an interface it names, or a deployment rule in its section 6. Where the spec is silent, the pack is silent: it does not pin exact messages, private helper names or tuned constants. If a test seems to ask for something the spec does not say, write it in your review log and ask your instructor. Do not edit the test.

| File | Tests | Covers (SPEC section) |
|---|---|---|
| `test_ingest.py` | 19 | Ingest, front matter, chunk ids, index freshness (2.1, 3) |
| `test_retrieval.py` | 17 | BM25, dense, fusion, re-rank, rewrite, relevance (2.2) |
| `test_refusal_gate.py` | 35 | Refuse before generating, floors, answered and refused rates (2.3) |
| `test_answering.py` | 53 | Generate, validate, repair, degrade, spend cap (2.4 to 2.7) |
| `test_evalgate.py` | 14 | Eval metrics, thresholds, gate exit code (2.9, 4) |
| `test_gateway.py` | 44 | HTTP behaviour, status codes, start-up without a key (2.8, 4) |
| `test_deploy_files.py` | 6 | Dockerfile, compose, ignore files, settings template (6) |
| `test_round2.py` | 2 | Start-up without a key; a superseded source needs a current one (2.5, 3) |

Instructors also run a larger pack against the reference solution. The extra tests check reference details that the spec does not require, so you do not receive them and do not need to pass them.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
