"""Development / held-out split of eval/golden.jsonl, by a fixed rule, written to eval/split.json.

Rule: inside each category, take the items in file order; the 2nd, 5th, 8th, ... (positions 1, 4, 7 counting from 0)
are held out, the rest are the development set. Every category has items in both sets. Use the development set to
diagnose and to tune. Measure on the held-out set only after the change, and do not read its model replies while tuning.

    python3 eval/split.py            # rewrite eval/split.json
    python3 eval/split.py --check    # exit 1 if eval/split.json does not match the rule and the golden set
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(HERE, "golden.jsonl")
SPLIT = os.path.join(HERE, "split.json")
RULE = "within each category, in file order, positions 1, 4, 7, ... (from 0) are held out; the rest are development"


def compute(golden_path=GOLDEN):
    seen, dev, held = {}, [], []
    with open(golden_path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            item = json.loads(line)
            n = seen.get(item["category"], 0)
            seen[item["category"]] = n + 1
            (held if n % 3 == 1 else dev).append(item["id"])
    return {"rule": RULE, "development": dev, "heldout": held}


def main(argv):
    want = compute()
    if "--check" in argv:
        try:
            have = json.load(open(SPLIT, encoding="utf-8"))
        except (OSError, ValueError):
            have = None
        return 0 if have == want else 1
    with open(SPLIT, "w", encoding="utf-8") as fh:
        json.dump(want, fh, indent=1)
        fh.write("\n")
    print("development %d, held out %d" % (len(want["development"]), len(want["heldout"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
