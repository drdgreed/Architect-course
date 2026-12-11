"""
reviewer.py -- the AI reviewer: scores a project submission (MP-6).

A submission is a dict of named artifacts (text):
    spec          SPEC.md with the learner's change list
    claude_md     CLAUDE.md
    review_log    review-log.md at the project root
    adr           an ADR (runtime, topology, or surface-and-runtime)
    test_results  pasted output of `python3 -m pytest`
    diff          optional: the diff a review log describes (the review-log rubric
                  says the reviewer is given the log plus the diff)

Design, following M3.1 and the spec's assessment architecture (section 10):
  * One judge call per rubric dimension, with only that dimension's artifacts in the
    prompt ("each dimension deserves its own judge", Demystifying evals).
  * Code-based checks run first and are passed to the judge as facts: pytest
    totals, review-log finding count, a named accountable owner, unfilled template
    placeholders, and whether any finding ended in "changed" or "rejected".
  * A dimension with no submitted evidence scores 0 without a model call. Absent
    evidence is a fact, not something for a model to estimate.
  * Caps: a dimension may carry `cap_if` ({"fact", "lt", "cap"}). If the fact is below
    the bar the score is capped. Example: the PP "Direction and review" 4-5 band needs
    at least three logged findings, so fewer than three caps it at 2.
  * The judge may answer unknown; unknown dimensions lower `coverage` and can block a pass.
  * The result is advisory. A person grades the 4 to 5 band (PP-3 README); the AI
    reviewer and the tests show a learner whether they are below 3.

Rubric kinds: "project" (PP rows from the READMEs), "artifact" (review-log and ADR rubrics,
with 0-5 `levels` copied from assessments/rubrics/*.md). Rubric JSON extends the transcript rubric with, per criterion:
    "artifacts": [names above], "anchors": {"low","mid","high"}, optional "cap_if".
The dimensions come from projects/pp*/README.md. Align the wording with
assessments/rubrics-self-assessment.md when that file changes.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .client import AnthropicJudgeClient, resolve_model
from .judge import (pass_decision, defang_tags, CriterionScore, DEFAULT_MAX_CHARS, DEFAULT_MIN_COVERAGE, check_self_preference,
                    judge_criteria, summarize, validate_rubric)

ARTIFACT_NAMES = ("spec", "claude_md", "review_log", "adr", "test_results", "diff")
ARTIFACT_LABELS = {
    "spec": "SPEC.md (with learner change list)",
    "claude_md": "CLAUDE.md",
    "review_log": "review log",
    "adr": "ADR",
    "test_results": "test results (pytest output)",
    "diff": "diff the review log describes",
}


# --- Code-based fact extraction ----------------------------------------------

def parse_pytest_summary(text: str) -> Dict[str, Optional[int]]:
    """Read counts from a pytest summary line such as '== 12 passed, 1 failed in 0.4s =='."""
    counts: Dict[str, Optional[int]] = {"passed": None, "failed": None, "errors": None, "skipped": None}
    for n, word in re.findall(r"(\d+)\s+(passed|failed|errors?|skipped)", text):
        key = "errors" if word.startswith("error") else word
        counts[key] = int(n)
    return counts


MIN_FINDING_WORDS = 20


def count_findings(log: str) -> int:
    """Count `## F<n>` sections that carry a real body and a Decision line (R-m3b-03).

    A bare heading counts for nothing: the section needs at least MIN_FINDING_WORDS words of
    text besides the heading and the Decision line, and a Decision line. Still a heuristic on
    learner-written text, so the judge sees it labelled as unverified.
    """
    parts = re.split(r"^(?=#{2,4}\s*F\d+\b)", log, flags=re.M)
    n = 0
    for part in parts:
        if not re.match(r"#{2,4}\s*F\d+\b", part):
            continue
        lines = part.splitlines()[1:]
        decision = [ln for ln in lines if re.search(r"\bDecision:", ln, flags=re.I)]
        body = " ".join(ln for ln in lines if ln not in decision)
        if decision and len(body.split()) >= MIN_FINDING_WORDS:
            n += 1
    return n


def extract_facts(artifacts: Dict[str, str]) -> Dict[str, Any]:
    facts: Dict[str, Any] = {}
    log = artifacts.get("review_log", "")
    if log:
        facts["review_findings"] = count_findings(log)
        facts["review_has_changed_or_rejected"] = bool(
            re.search(r"\*\*Decision:\*\*\s*(changed|rejected)", log, flags=re.I))
        m = re.search(r"\*\*Accountable owner:\*\*\s*(.+)", log)
        owner = m.group(1).strip() if m else ""
        facts["owner_named"] = bool(owner) and not owner.startswith("<")
    tr = artifacts.get("test_results", "")
    if tr:
        facts["pytest"] = parse_pytest_summary(tr)
    unfilled = {}
    for name, txt in artifacts.items():
        n = len(re.findall(r"<[a-z][^<>\n]{3,60}>", txt))
        if name in ("review_log", "adr", "spec", "claude_md") and n:
            unfilled[name] = n
    facts["possible_unfilled_placeholders"] = unfilled
    return facts


def _facts_text(facts: Dict[str, Any]) -> str:
    return "\n".join("- %s: %s" % (k, v) for k, v in facts.items())


# --- Result -------------------------------------------------------------------

@dataclass
class ReviewResult:
    rubric_name: str
    criterion_scores: List[CriterionScore]
    overall_score: float
    overall_score_pct: float
    coverage: float
    pass_threshold: float
    passed: bool
    model_used: str
    facts: Dict[str, Any]
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "rubric": self.rubric_name, "overall_score_pct": round(self.overall_score_pct, 1),
            "coverage": round(self.coverage, 3), "passed": self.passed,
            "pass_threshold_pct": round(self.pass_threshold * 100, 1), "model": self.model_used,
            "facts": self.facts, "warnings": list(self.warnings),
            "criteria": [{"id": c.criterion_id, "name": c.criterion_name, "score": c.score,
                          "max": c.max_score, "weight": c.weight, "rationale": c.rationale,
                          "note": c.note} for c in self.criterion_scores],
        }


# --- Review -------------------------------------------------------------------

def review_submission(
    artifacts: Dict[str, str],
    rubric: Dict[str, Any],
    *,
    client: Any = None,
    model: Optional[str] = None,
    generated_by: Optional[str] = None,
    seed: Optional[int] = None,
    pass_threshold: Optional[float] = None,
    min_coverage: float = DEFAULT_MIN_COVERAGE,
    max_chars: int = DEFAULT_MAX_CHARS,
    min_findings: int = 3,
) -> ReviewResult:
    validate_rubric(rubric)
    unknown_names = [k for k in artifacts if k not in ARTIFACT_NAMES]
    if unknown_names:
        raise ValueError("unknown artifact names: %s (use %s)" % (unknown_names, ARTIFACT_NAMES))
    client = client or AnthropicJudgeClient()
    model = resolve_model(model)
    present = {k: v for k, v in artifacts.items() if v and v.strip()}
    facts = extract_facts(present)
    rng = random.Random(seed)
    scores: List[CriterionScore] = []
    warnings = check_self_preference(model, generated_by)
    n = len(rubric["criteria"])

    for crit in rubric["criteria"]:
        weight = float(crit.get("weight", 1.0 / n))
        wanted = crit.get("artifacts") or list(ARTIFACT_NAMES)
        have = [a for a in wanted if a in present]
        hi = float(crit.get("scale", {"max": 5})["max"])
        if not have:
            scores.append(CriterionScore(
                criterion_id=crit["id"], criterion_name=crit["name"], score=float(crit.get("scale", {"min": 0})["min"]),
                max_score=hi, weight=weight,
                rationale="No evidence submitted. Expected one of: %s." % ", ".join(wanted),
                note="no model call: required artifacts absent"))
            continue
        text = "\n\n".join('<artifact name="%s">\n%s\n</artifact>' % (a, defang_tags(present[a]))
                           for a in have)
        sub, _raw, w = judge_criteria(
            client, model, rubric.get("name", "project rubric"), rubric.get("description", ""),
            [crit], "project artifacts: " + ", ".join(ARTIFACT_LABELS[a] for a in have), text,
            facts=_facts_text(facts), rng=rng, max_chars=max_chars)
        warnings.extend(w)
        cs = sub[0]
        cap = crit.get("cap_if")
        if cap and cs.known:
            val = facts.get(cap["fact"])
            if val is None:
                val = 0  # a missing fact fails the bar: no log means no logged findings (fail closed)
            hit = False
            if "lt" in cap:
                bar = min_findings if cap["lt"] == "min_findings" else cap["lt"]
                hit = val < bar
            elif "eq" in cap:
                hit = val == cap["eq"]
            if hit and cs.score > cap["cap"]:
                cs.note = ("capped from %g to %g: fact %s=%s fails the bar"
                           % (cs.score, cap["cap"], cap["fact"], val))
                cs.score = float(cap["cap"])
        scores.append(cs)

    overall, coverage = summarize(scores)
    threshold = pass_threshold if pass_threshold is not None else rubric.get("pass_threshold", 0.70)
    return ReviewResult(
        rubric_name=rubric.get("name", "project rubric"), criterion_scores=scores,
        overall_score=overall, overall_score_pct=round(overall * 100, 1), coverage=coverage,
        pass_threshold=threshold, passed=pass_decision(overall, coverage, threshold, min_coverage),
        model_used=model, facts=facts, warnings=warnings)
