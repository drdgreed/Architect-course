"""
CLI. Run from the assessments/ directory:

  python3 -m judge transcript <transcript.txt> <rubric.json> [--model ID] [--generated-by ID]
  python3 -m judge project <rubric.json> [--spec F] [--claude-md F] [--review-log F] [--adr F]
                           [--test-results F] [--model ID] [--generated-by ID]
  python3 -m judge drift <rubric.json> <calibration_set.json> [--model ID]

Needs the `anthropic` package and ANTHROPIC_API_KEY. Exit codes: 0 pass, 1 fail (drift: a flag), 2 drift with no baseline saved yet (add --save-baseline PATH to write one), 3 error.
"""
import argparse
import json
import sys

from .calibration import load_calibration_set, make_baseline, run_drift_check
from .judge import score
from .reviewer import review_submission


def main(argv=None):
    p = argparse.ArgumentParser(prog="python3 -m judge")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("transcript"); t.add_argument("transcript"); t.add_argument("rubric")
    pr = sub.add_parser("project"); pr.add_argument("rubric")
    for name in ("spec", "claude-md", "review-log", "adr", "test-results"):
        pr.add_argument("--" + name)
    d = sub.add_parser("drift"); d.add_argument("rubric"); d.add_argument("calibration_set")
    d.add_argument("--save-baseline", metavar="PATH",
                   help="write the baseline (make_baseline of this run) to PATH as JSON")
    for sp in (t, pr, d):
        sp.add_argument("--model"); 
    for sp in (t, pr):
        sp.add_argument("--generated-by")
    a = p.parse_args(argv)
    try:
        rubric = json.load(open(a.rubric, encoding="utf-8"))
        if a.cmd == "transcript":
            res = score(open(a.transcript, encoding="utf-8").read(), rubric, model=a.model, generated_by=a.generated_by)
            print(json.dumps(res.to_dict(), indent=2)); return 0 if res.passed else 1
        if a.cmd == "project":
            arts = {}
            for name in ("spec", "claude_md", "review_log", "adr", "test_results"):
                path = getattr(a, name)
                if path:
                    arts[name] = open(path, encoding="utf-8").read()
            res = review_submission(arts, rubric, model=a.model, generated_by=a.generated_by)
            print(json.dumps(res.to_dict(), indent=2)); return 0 if res.passed else 1
        from .client import AnthropicJudgeClient
        rep = run_drift_check(AnthropicJudgeClient(), rubric, load_calibration_set(a.calibration_set), model=a.model)
        if a.save_baseline:
            if "cannot_run" in rep["flag_codes"]:
                raise ValueError("not saving a baseline: the judge returned too little to calibrate on")
            with open(a.save_baseline, "w", encoding="utf-8") as fh:
                json.dump(make_baseline(rep), fh, indent=2)
        rep.pop("scores", None)
        print(json.dumps(rep, indent=2))
        # Exit codes follow the structured flag_codes, never the wording of a flag.
        if rep.get("status") == "no_baseline" and "cannot_run" not in rep["flag_codes"]:
            return 2
        return 1 if rep["flags"] else 0
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc, file=sys.stderr); return 3


if __name__ == "__main__":
    sys.exit(main())
