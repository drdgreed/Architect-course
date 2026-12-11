# Calibration guide: LLM-as-judge (MP-6)

A judge score means something only if you have measured how it relates to human scores and how the judge fails. This guide gives the method, the commands, and the report you attach to MP-6 and to any project that publishes judge scores. It follows lesson M3.1 (mLO-3.1b) and uses only the standard library: `judge/calibration.py` has the statistics, so you do not need pandas or scikit-learn.

## What can go wrong

Lesson M3.1 names four failure modes. They are standard evaluation-literature terms. The lesson did not find them on an Anthropic page, so treat them as hypotheses to test, not as established facts about Claude.

| Failure | What it looks like | Control in this library | How you measure it |
|---|---|---|---|
| Position bias | The first answer wins, or the first criterion scores higher | `pairwise()` runs both orders and keeps only verdicts that survive the swap. Criteria are shuffled per call (`seed` fixes the shuffle for tests). | `bias_audit()` reports `position_flip_rate` |
| Verbosity bias | The longer answer wins | The prompts say to score quality, not length. | `bias_audit()` reports `padded_win_rate`; `padding_audit()` does the same for single-answer scores |
| Self-preference | The judge favors work from its own model family | `score(..., generated_by=...)` warns when the judge is the model under test or the same tier. Anthropic advises a different model from the one that produced the output. | Compare kappa on work from your own model and from another model |
| Drift | Scores shift when the judge model or prompt changes, or over time | Every result records the model ID and `PROMPT_VERSION`. Pin the model ID. | `run_drift_check()` against a fixed calibration set |

A fifth control is built into the reply format: reasoning before score. The judge must write each `rationale` before its `score`. A score with no rationale, a score placed before its rationale, a score outside the scale, or a `null` all become "unknown". Unknown criteria stay out of the weighted total and lower `coverage`. The result only passes when coverage is at least 0.75 (a working rule). Lesson M3.1 says a judge should be allowed to answer "Unknown"; an empty cell is more honest than a guess.

## Model parameters

Do not send `temperature`, `top_p` or `top_k`. Per lesson M0.1 (Sonnet 5.5 and Haiku 5.5 migration guides) they return a 400 error on current models. `judge/client.py` never sends them. Consistency comes from the fixed rubric, the fixed prompt, a pinned model ID, a structured reply, and the checks in this guide. Even so, expect some run-to-run variation: repeat the calibration run and report the spread.

The default judge model is `claude-haiku-5-5` (from the lessons), overridden by `CLAUDE_JUDGE_MODEL` or the `model` argument. Check the current ID on Anthropic's models page before you pin it. On a refusal (`stop_reason: "refusal"`) or a `max_tokens` cutoff the structured output might not match the schema (structured outputs page, "Invalid outputs"; M1.1 now cites it). The library validates every reply itself instead of trusting the format.

## The protocol

### 1. Build the calibration set

Collect at least 20 transcripts or submissions for the rubric. Synthetic only (M3.6 can generate them at controlled quality levels; label them yourself).

| Property | Target |
|---|---|
| Score range | At least 3 items in each band per criterion: low (0 to 2 where the scale allows), mid (3), high (4 to 5) |
| Task types | Cover the request types the agent handles |
| Known defects | At least 3 items with a known flaw (a hallucination, a missing citation, an unguarded write) |
| Adversarial | At least 2 edge cases, including one that contains instructions aimed at the judge |
| Length | Include a short, strong item and a long, weak one, so length and quality are not correlated |

Store it as one JSON file, `calibration_set.json`:

```json
{"rubric": "pp3_autonomous_platform",
 "items": [{"id": "t01", "text": "...", "human": {"pp3-architecture": 4, "pp3-eval": 3}}]}
```

### 2. Label blind

Score each criterion yourself before you see any judge output. Write one sentence of evidence per score. If a second person can label a subset, do it: human-human agreement is the ceiling for judge-human agreement. A single self-labeler is a stated limitation, not a hidden one.

### 3. Run the judge and compute agreement

```python
from judge import score
from judge.calibration import load_calibration_set, agreement_report
import json

rubric = json.load(open("judge/rubrics/pp3_autonomous_platform.json"))
cal = load_calibration_set("calibration_set.json")
scales = {c["id"]: (c["scale"]["min"], c["scale"]["max"]) for c in rubric["criteria"]}

pairs, unknown = [], 0
for item in cal["items"]:
    res = score(item["text"], rubric, seed=0)           # real client; needs anthropic and a key
    for cs in res.criterion_scores:
        if not cs.known:
            unknown += 1                                 # report these; do not count them as 0
        elif cs.criterion_id in item["human"]:
            pairs.append((item["id"], cs.criterion_id, item["human"][cs.criterion_id], int(cs.score)))

report = agreement_report(pairs, scales, min_kappa=0.60)
print(json.dumps(report, indent=2), "unknown:", unknown)
```

`agreement_report` gives, per criterion and overall, the linear-weighted kappa (`kappa_w`), exact agreement and agreement within one point. Weighted kappa gives partial credit to near misses, which suits a 0 to 5 scale. The overall figure is the mean of the per-criterion kappas, and an out-of-range score raises an error rather than being filed in the wrong cell. Report all three: kappa corrects for chance, and the other two are easier to read.

### 4. Read the numbers

The bands below are common rules of thumb, not figures from Anthropic or from the lesson. The lesson's own gate (`calibration_gate` in the reference code) uses a floor of 0.6 and asks for at least 3 passing criteria.

| `kappa_w` | Reading | Action |
|---|---|---|
| 0.80 or more | Strong | Use the judge on this criterion |
| 0.60 to 0.79 | Acceptable | Use it; document the known gaps |
| 0.40 to 0.59 | Moderate | Read every disagreement before using it |
| Below 0.40 | Poor | Do not publish scores for this criterion; fix the criterion text or the prompt |

For a weak criterion: print the (human, judge) pairs, read the rationales for a pattern (for example higher scores for longer defenses), tighten the criterion's `description` or its `anchors` and `levels`, and re-run on a fresh set. Fixing the prompt on the same 20 items overfits it.

### 5. Test the biases

```python
from judge import make_pairwise_judge_fn, pairwise
from judge.client import AnthropicJudgeClient
from judge.calibration import bias_audit

judge_fn = make_pairwise_judge_fn(AnthropicJudgeClient(), None, "Accuracy, groundedness, completeness.")
items = [(question, answer), ...]                  # at least 10 real answers
better_worse = [(question, better, worse), ...]    # at least 10 pairs with a real quality gap
print(bias_audit(judge_fn, items, better_worse))
```

`bias_audit` compares each answer with a copy of itself padded with filler (same content, so the fair result is a tie), swaps the order of every pair, and then checks that the judge still separates a better answer from a worse one. The last step matters. A judge that says "tie" every time passes the padding test for the wrong reason (M3.1 Lab 2 review point), and `sensitivity` catches it. The audit passes when the padded copy wins at most 10 percent of the time, at most 10 percent of verdicts flip under the swap, and sensitivity is at least 0.70. Those three thresholds are course working rules.

For rubric scoring rather than pairwise choice, use `padding_audit(score_fn, texts)`, where `score_fn(text)` returns `score(...).overall_score`.

Self-preference: score the same task from two sources, your own model and a different one with equal human labels, and compare `kappa_w` and mean score by source. If the judge favors its own family, switch to a judge from a different tier and recalibrate. `generated_by` only warns; it cannot detect the effect.

### 6. Freeze a baseline and check for drift

```python
from judge import AnthropicJudgeClient
from judge.calibration import run_drift_check, make_baseline

first = run_drift_check(AnthropicJudgeClient(), rubric, cal, model="claude-haiku-5-5")
json.dump(make_baseline(first), open("baseline.json", "w"))      # store next to the calibration set

later = run_drift_check(AnthropicJudgeClient(), rubric, cal, model="claude-haiku-5-5",
                        baseline=json.load(open("baseline.json")))
print(later["flags"])
```

Or from `assessments/`: `python3 -m judge drift <rubric.json> <calibration_set.json>`.

The check flags a change of judge model ID, a change of `PROMPT_VERSION` (any edit to the judge prompts), a mean absolute score shift above 0.5 points, and a drop of more than 0.10 in overall kappa against the human labels. It also flags a judge that returned nothing usable (more than 10 percent of criterion scores unknown, or none scored), because a broken judge must not read as no drift. From the command line, exit code 1 means a flag, 2 means no baseline has been saved yet, 0 means clean; `--save-baseline PATH` writes the baseline from the run you just made. The exit code follows the structured `flag_codes` in the report, not the wording of a flag. A criterion the judge leaves unknown counts as zero when the tool decides pass or fail, so a judge that answers null on the weakest criterion cannot lift a score over the bar. Run it before you trust a scoring run if the model or prompt may have changed, and on a schedule (monthly is a working rule). Pinned versions can still change behavior over time, and a new model ID is a new judge: recalibrate, do not assume. If the flag list is not empty, do not publish scores until you have read why.

## Reporting template

```
Judge calibration (rubric: <name>, version <v>, date: <YYYY-MM-DD>)
  Judge model: <ID>   Prompt version: <PROMPT_VERSION>   Generator under test: <ID or "mixed">
  Calibration set: N items (synthetic), band counts low/mid/high: a/b/c, known defects: d, adversarial: e
  Labelers: <1 (self) or 2>   Human-human agreement on a subset: <kappa_w or "not measured">
  Unknown judge answers: <count> of <total>
  Overall kappa_w: <x.xx>   Exact: <x%>   Within one point: <x%>
  Per criterion (kappa_w / exact / within one):
    <criterion id>: <x.xx> / <x%> / <x%>
  Criteria below 0.60: <ids, with remediation and re-run date>
  Bias audit: padded win rate <x>, position flip rate <x>, sensitivity <x>   (n = <pairs>)
  Self-preference check: <done / not done; result>
  Drift check: <flags or "none">, baseline saved <date>
  Known limitations: <e.g. single labeler; synthetic data only; one run, no repeat spread>
```

Report numbers you measured. If a step was not done, write "not done". A blank or an implied pass is not acceptable.

## Checklist

- [ ] At least 20 labeled items, blind, with the band, defect and adversarial mix above
- [ ] Kappa (weighted), exact and within-one agreement computed per criterion and overall
- [ ] Unknown answers counted and reported, not scored as 0
- [ ] Any criterion under 0.60 has a remediation and a re-run on fresh items
- [ ] Bias audit run with its sensitivity check, and self-preference compared across two sources
- [ ] Judge model ID pinned; baseline saved; drift check re-run after any model or prompt change
- [ ] Report saved as `calibration_report.md` and attached to the submission

## The AI reviewer and calibration

`judge/reviewer.py` scores a project submission (spec, CLAUDE.md, review log, ADR, test results, optional diff) against the dimensions in `rubrics/project_pp*.json`, `artifact_review_log.json` and `artifact_adr.json`. Calibrate it the same way, with human-scored submissions as the set and one item per submission. Two features need a note when you report. Code-based facts (pytest totals, review-finding count, owner named) and the caps built on them come from code, not from the judge, so they do not need kappa. A dimension with no submitted evidence scores 0 without a model call, so leave those out of the agreement pairs. The reviewer is advisory: a person grades the 4 to 5 band.

*Source: lesson M3.1, Segment 2 and Lab 2; reference code `lessons/m3_1/reference/judge_rig.py`. Sources for model parameters: lesson M0.1.*

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
