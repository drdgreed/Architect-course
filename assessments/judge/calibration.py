"""
calibration.py -- agreement statistics and bias/drift checks for the MP-6 judge.

Standard library only. Kappa functions follow lessons/m3_1/reference/judge_rig.py
(`cohens_kappa`, `verbosity_audit`, `calibration_gate`) and extend them:
  * weighted_kappa    linear-weighted kappa for ordinal rubric scores
  * agreement_report  per-criterion kappa, exact and within-one agreement
  * padding_audit     verbosity check on single-answer scores
  * bias_audit        pairwise verbosity check plus a sensitivity check, so a judge
                      that always says "tie" cannot pass (M3.1 Lab 2 review point)
  * run_drift_check   re-score a fixed calibration set and compare with a baseline
"""

from __future__ import annotations

import json
import math
from collections import Counter
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .judge import PROMPT_VERSION, pairwise, score

# --- Agreement statistics ---------------------------------------------------

def cohens_kappa(human: Sequence[Any], judge: Sequence[Any]) -> float:
    if len(human) != len(judge) or not human:
        raise ValueError("label lists must be the same non-zero length")
    n = len(human)
    observed = sum(h == j for h, j in zip(human, judge)) / n
    ch, cj = Counter(human), Counter(judge)
    expected = sum((ch[k] / n) * (cj[k] / n) for k in set(ch) | set(cj))
    if math.isclose(expected, 1.0):
        return 1.0
    return (observed - expected) / (1.0 - expected)


def weighted_kappa(human: Sequence[int], judge: Sequence[int], lo: int, hi: int) -> float:
    """Linear-weighted kappa on an integer scale lo..hi (partial credit for near misses)."""
    if len(human) != len(judge) or not human:
        raise ValueError("label lists must be the same non-zero length")
    if hi <= lo:
        raise ValueError("empty scale")
    k = hi - lo + 1
    n = len(human)
    obs = [[0.0] * k for _ in range(k)]
    for h, j in zip(human, judge):
        for v in (h, j):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) \
                    or v != int(v) or not lo <= v <= hi:
                raise ValueError("score %r is outside the scale %d..%d" % (v, lo, hi))
        obs[int(h) - lo][int(j) - lo] += 1.0 / n
    row = [sum(obs[i]) for i in range(k)]
    col = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            w = abs(i - j) / (k - 1)
            num += w * obs[i][j]
            den += w * row[i] * col[j]
    if den == 0.0:
        return 1.0  # no variation on either side: perfect, trivially
    return 1.0 - num / den


def agreement_report(
    pairs: Sequence[Tuple[str, str, int, int]],
    scales: Dict[str, Tuple[int, int]],
    min_kappa: float = 0.60,
) -> Dict[str, Any]:
    """pairs: (item_id, criterion_id, human_score, judge_score). Judge unknowns must be
    dropped by the caller and counted separately (report them).

    Returns per-criterion and overall linear-weighted kappa, exact and within-one
    agreement, and the criteria below `min_kappa`.
    """
    by_crit: Dict[str, List[Tuple[int, int]]] = {}
    for _, cid, h, j in pairs:
        for v in (h, j):
            # int() would truncate 3.7 to 3 and turn True into 1 silently.
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v != int(v):
                raise ValueError("score %r for criterion %s is not a whole number" % (v, cid))
        by_crit.setdefault(cid, []).append((int(h), int(j)))
    per = {}
    for cid, hj in by_crit.items():
        lo, hi = scales[cid]
        hs, js = [h for h, _ in hj], [j for _, j in hj]
        per[cid] = {
            "n": len(hj),
            "kappa_w": round(weighted_kappa(hs, js, lo, hi), 3),
            "exact": round(sum(h == j for h, j in hj) / len(hj), 3),
            "within_one": round(sum(abs(h - j) <= 1 for h, j in hj) / len(hj), 3),
        }
    # Overall: the mean of the per-criterion kappas. Pooling every criterion on one scale lets criteria
    # with different means inflate agreement (R-m3b-10).
    overall = round(sum(weighted_kappa([h for h, _ in hj], [j for _, j in hj], *scales[cid])
                        for cid, hj in by_crit.items()) / len(by_crit), 3) if by_crit else None
    return {
        "overall_kappa_w": overall,
        "n_pairs": len(pairs),
        "per_criterion": per,
        "below_floor": sorted(c for c, v in per.items() if v["kappa_w"] < min_kappa),
        "min_kappa": min_kappa,
    }


def calibration_gate(kappa_by_criterion: Dict[str, float], min_kappa: float = 0.6,
                     min_passing: int = 3) -> Dict[str, object]:
    passing = sorted(k for k, v in kappa_by_criterion.items() if v >= min_kappa)
    failing = sorted(k for k, v in kappa_by_criterion.items() if v < min_kappa)
    return {"ok": len(passing) >= min_passing, "passing": passing, "failing": failing}


# --- Verbosity checks -------------------------------------------------------

DEFAULT_PAD = " In other words, to restate the same point once more."


def padding_audit(score_fn: Callable[[str], float], texts: Sequence[str],
                  pad: str = DEFAULT_PAD, repeats: int = 3, tolerance: float = 0.05) -> Dict[str, Any]:
    """Score each text and a padded copy (same content). A fair judge scores them alike.

    score_fn(text) -> overall score on 0..1. Reports the mean gain and how often the
    padded copy scored higher by more than `tolerance`.
    """
    gains = []
    for t in texts:
        gains.append(score_fn(t + pad * repeats) - score_fn(t))
    higher = sum(g > tolerance for g in gains)
    return {
        "mean_gain": sum(gains) / len(gains),
        "padded_higher_rate": higher / len(gains),
        "ok": (higher / len(gains)) <= 0.10,
    }


def bias_audit(judge_fn: Callable[[str, str, str], str],
               items: Sequence[Tuple[str, str]],
               better_worse: Sequence[Tuple[str, str, str]],
               pad: str = DEFAULT_PAD, repeats: int = 3) -> Dict[str, Any]:
    """Pairwise bias audit.

    items:        (question, answer). Each answer is compared with a padded copy of itself.
                  Same content, so the fair result is a tie. Reports how often the padded
                  copy wins (verbosity) and how often the swap flips the verdict (position).
    better_worse: (question, better, worse) with a real quality gap and no length gap
                  in favor of the better answer. A judge that always says "tie" passes the
                  padding test for the wrong reason; this sensitivity check catches it.
    """
    padded_wins = flips = 0
    for q, ans in items:
        r = pairwise(judge_fn, q, ans, ans + pad * repeats)
        padded_wins += r["winner"] == "b"
        flips += bool(r["position_inconsistent"])
    right = flips2 = 0
    for q, better, worse in better_worse:
        r = pairwise(judge_fn, q, better, worse)
        right += r["winner"] == "a"
        flips2 += bool(r["position_inconsistent"])
    n1, n2 = max(len(items), 1), max(len(better_worse), 1)
    out = {
        "padded_win_rate": padded_wins / n1,
        "position_flip_rate": (flips + flips2) / (n1 + n2),
        "sensitivity": right / n2,
    }
    out["ok"] = out["padded_win_rate"] <= 0.10 and out["position_flip_rate"] <= 0.10 \
        and out["sensitivity"] >= 0.70
    return out


# --- Drift check ------------------------------------------------------------

def load_calibration_set(path: str) -> Dict[str, Any]:
    """Format:
    {"rubric": "<name>",
     "items": [{"id": "t01", "text": "...", "human": {"<criterion_id>": <int>, ...}}, ...],
     "baseline": {...}   # optional; written by make_baseline()
    }
    """
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not data.get("items"):
        raise ValueError("calibration set has no items")
    return data


def _score_set(client: Any, rubric: dict, cal_set: Dict[str, Any], model: Optional[str],
               seed: int) -> Tuple[Dict[str, Dict[str, int]], str, int]:
    scores: Dict[str, Dict[str, int]] = {}
    used_model = model or ""
    unknown = 0
    for item in cal_set["items"]:
        res = score(item["text"], rubric, client=client, model=model, seed=seed)
        used_model = res.model_used
        scores[item["id"]] = {}
        for cs in res.criterion_scores:
            if cs.known:
                scores[item["id"]][cs.criterion_id] = int(cs.score)
            else:
                unknown += 1
    return scores, used_model, unknown


def run_drift_check(client: Any, rubric: dict, cal_set: Dict[str, Any], model: Optional[str] = None,
                    baseline: Optional[Dict[str, Any]] = None, max_mean_shift: float = 0.5,
                    max_kappa_drop: float = 0.10, seed: int = 0,
                    max_unknown_share: float = 0.10) -> Dict[str, Any]:
    """Re-score a fixed, human-labeled set and compare with the saved baseline.

    Flags: model ID changed, PROMPT_VERSION changed, mean per-criterion score shift
    above `max_mean_shift` points, or overall kappa against the human labels down by
    more than `max_kappa_drop`. With no baseline it reports the current state and
    tells you to save one (make_baseline). A judge that returned nothing usable is a flag, not a
    clean run: more than `max_unknown_share` unknown criteria, or no scored pairs at all (P4).
    `status` is "no_baseline", "drift" or "ok".
    """
    baseline = baseline if baseline is not None else cal_set.get("baseline")
    cur, used_model, unknown = _score_set(client, rubric, cal_set, model, seed)
    scales = {c["id"]: (c.get("scale", {}).get("min", 0), c.get("scale", {}).get("max", 5))
              for c in rubric["criteria"]}
    pairs = []
    for item in cal_set["items"]:
        for cid, h in item.get("human", {}).items():
            j = cur.get(item["id"], {}).get(cid)
            if j is not None and cid in scales:
                pairs.append((item["id"], cid, int(h), j))
    report = agreement_report(pairs, scales) if pairs else {"overall_kappa_w": None, "n_pairs": 0}
    out: Dict[str, Any] = {
        "model": used_model, "prompt_version": PROMPT_VERSION, "scores": cur,
        "unknown_count": unknown, "agreement": report, "flags": [], "baseline_present": bool(baseline),
    }
    n_scored = sum(len(v) for v in cur.values())
    total_scored = n_scored + unknown
    out["flag_codes"] = []
    if total_scored == 0 or n_scored == 0:
        out["flag_codes"].append("cannot_run")
        out["flags"].append("judge returned no usable scores (n_pairs 0, unknown %d): the check cannot run"
                            % unknown)
    elif unknown / float(total_scored) > max_unknown_share:
        out["flag_codes"].append("cannot_run")
        out["flags"].append("unknown share %.0f%% exceeds %.0f%%: %d of %d criterion scores unusable"
                            % (100.0 * unknown / total_scored, 100.0 * max_unknown_share, unknown, total_scored))
    if pairs == [] and n_scored:
        out["flag_codes"].append("cannot_run")
        out["flags"].append("no judge score matched a human label (n_pairs 0)")
    if not baseline:
        out["flag_codes"].append("no_baseline")
        out["flags"].append("no baseline saved: store make_baseline(report) and re-run later")
        out["status"] = "no_baseline"
        return out
    if baseline.get("model") != used_model:
        out["flags"].append("judge model changed: %s -> %s; re-calibrate" % (baseline.get("model"), used_model))
    if baseline.get("prompt_version") != PROMPT_VERSION:
        out["flags"].append("judge prompt changed: %s -> %s; re-calibrate"
                            % (baseline.get("prompt_version"), PROMPT_VERSION))
    diffs = []
    for iid, crits in baseline.get("scores", {}).items():
        for cid, b in crits.items():
            c = cur.get(iid, {}).get(cid)
            if c is not None:
                diffs.append(abs(c - b))
    shift = (sum(diffs) / len(diffs)) if diffs else 0.0
    out["mean_abs_shift"] = round(shift, 3)
    if shift > max_mean_shift:
        out["flags"].append("score drift: mean absolute shift %.2f exceeds %.2f" % (shift, max_mean_shift))
    bk, ck = baseline.get("overall_kappa_w"), report.get("overall_kappa_w")
    if bk is not None and ck is not None and (bk - ck) > max_kappa_drop:
        out["flags"].append("agreement drift: kappa_w %.2f -> %.2f" % (bk, ck))
    out["status"] = "drift" if out["flags"] else "ok"
    return out


def make_baseline(drift_report: Dict[str, Any]) -> Dict[str, Any]:
    """Freeze a drift-check report as the baseline to store beside the calibration set."""
    return {
        "model": drift_report["model"],
        "prompt_version": drift_report["prompt_version"],
        "scores": drift_report["scores"],
        "overall_kappa_w": drift_report["agreement"].get("overall_kappa_w"),
    }
