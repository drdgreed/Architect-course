"""CU-0.4 checker: does a short diff review look like a real review?

Usage: python3 review_check.py review.md [seeded.diff]

It is a floor, not a judge. It accepts reviews that list what the change does and what it leaves untested,
under any sensible heading, and it rejects an empty review, placeholders, text copied from the diff, duplicated
bullets, and bullets that barely touch the diff. It reads English only. It cannot tell whether your claims are true, and a careful
nonsense review that borrows a few words from the diff can still pass. A person reads the review.
"""
import re
import sys

MIN_DOES = 2
MIN_DOES_WORDS = 5
MIN_NOT_TESTED_WORDS = 6
COPY_RATIO = 0.85
PLACEHOLDER_WORDS = re.compile(r"\b(todo|tbd|lorem ipsum|fill in|your answer|xxx)\b", re.I)
PLACEHOLDER_WHOLE = re.compile(r"^(?:n/?a|none|\.{2,}|\u2026|-+|\?+)$", re.I)
NOT_TESTED_HEADING = re.compile(r"not (?:be )?(?:test|cover|check|exercis)|untested|uncovered|unchecked|gap|miss|risk"
                                r"|no test|n.t test|blind spot|left out", re.I)
DOES_HEADING = re.compile(r"does|change|summary|overview|what|adds|behaviou?r|review", re.I)
TEST_WORDS = re.compile(r"\b(test|tests|tested|testing|untested|cover|covers|covered|coverage|check|checks|checked"
                        r"|exercise|exercises|exercised|assert|asserts|pass|passes|never|nothing|no|not|missing"
                        r"|unchecked|without|nobody|none)\b", re.I)
MIN_DOES_DIFF_WORDS = 1
MIN_REVIEW_DIFF_WORDS = 4
STOP = {"this", "that", "with", "from", "have", "return", "returns", "self", "test", "tests", "import",
        "assert", "def", "none", "true", "false", "the", "and", "for"}


def _words(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("_", " "))


def _heading(line):
    """Return the heading text for a '#' line or a line that is only bold text, else None."""
    s = line.strip()
    if s.startswith("#"):
        return s.lstrip("#").strip()
    m = re.match(r"^(?:\*\*|__)(.+?)(?:\*\*|__)\s*:?\s*$", s)
    return m.group(1) if m else None


def _sections(text):
    """Split into {"does": [bullets], "not": [bullets]} using the headings."""
    current = None
    out = {"does": [], "not": []}
    for line in text.splitlines():
        s = line.strip()
        h = _heading(s)
        if h is not None:
            h = h.rstrip(":").strip()
            if NOT_TESTED_HEADING.search(h):
                current = "not"
            elif DOES_HEADING.search(h):
                current = "does"
            else:
                current = None
            continue
        m = re.match(r"^(?:[-*]|\d+[.)])\s+(.*\S)\s*$", s)
        if m and current and line[:1] not in " \t":
            out[current].append(m.group(1))
        elif m and current and out[current]:
            out[current][-1] += " " + m.group(1)  # an indented sub-bullet belongs to its parent
    return out


def _diff_lines(diff_text):
    lines = []
    for raw in diff_text.splitlines():
        if raw.startswith(("+++", "---", "@@")):
            continue
        body = raw[1:] if raw[:1] in "+- " else raw
        w = _words(body)
        if w:
            lines.append(w)
    return lines


def _stem(w):
    return w[:-1] if len(w) >= 5 and w.endswith("s") else w


def _identifiers(diff_text):
    vocab = set()
    for raw in diff_text.splitlines():
        if raw.startswith("+") and not raw.startswith("+++"):
            vocab.update(_stem(w) for w in _words(raw) if len(w) >= 4 and not w.isdigit() and w not in STOP)
    return vocab


def _copied(bullet, diff_lines, vocab_all):
    w = _words(bullet)
    if len(w) < 5:
        return False
    joined = " ".join(w)
    for dl in diff_lines:
        if len(dl) >= 4 and " ".join(dl) in joined and len(dl) / len(w) >= 0.7:
            return True
        if len(w) >= 4 and joined in " ".join(dl):
            return True
    return sum(1 for x in w if x in vocab_all) / len(w) >= COPY_RATIO


def check_review(text, diff_text):
    """Return a list of problems. An empty list means the review is accepted."""
    problems = []
    if not text or not text.strip():
        return ["the review is empty"]
    sec = _sections(text)
    does, notest = sec["does"], sec["not"]
    if len(does) < MIN_DOES:
        problems.append("list at least %d things the change does under a heading such as '## What the change does'" % MIN_DOES)
    if len(notest) < 1:
        problems.append("list at least 1 thing it does not test under a heading such as '## What it does not test'")
    bullets = does + notest
    seen = set()
    diff_lines = _diff_lines(diff_text)
    vocab_all = set(w for dl in diff_lines for w in dl)
    for b in bullets:
        low = b.lower()
        if PLACEHOLDER_WORDS.search(low) or PLACEHOLDER_WHOLE.match(low.strip().rstrip(".") or "."):
            problems.append("placeholder text: %r" % b[:40])
        norm = " ".join(_words(b))
        if norm in seen:
            problems.append("duplicate item: %r" % b[:40])
        seen.add(norm)
    for b in does:
        if len(_words(b)) < MIN_DOES_WORDS:
            problems.append("too short to say anything (need %d words): %r" % (MIN_DOES_WORDS, b[:40]))
    for b in notest:
        if len(_words(b)) < MIN_NOT_TESTED_WORDS:
            problems.append("say what is untested in at least %d words: %r" % (MIN_NOT_TESTED_WORDS, b[:40]))
    for b in bullets:
        if _copied(b, diff_lines, vocab_all):
            problems.append("looks copied from the diff, put it in your own words: %r" % b[:40])
    ids = _identifiers(diff_text)

    def touched(b):
        return {_stem(w) for w in _words(b)} & ids

    if bullets and len(touched(" ".join(bullets))) < MIN_REVIEW_DIFF_WORDS:
        problems.append("nothing in the review refers to anything in the diff")
    elif bullets:
        for b in does:
            if len(touched(b)) < MIN_DOES_DIFF_WORDS:
                problems.append("this item names too little of the diff (use at least %d word from it): %r"
                                % (MIN_DOES_DIFF_WORDS, b[:40]))
        for b in notest:
            if not touched(b):
                problems.append("this untested item names nothing from the diff: %r" % b[:40])
            elif not TEST_WORDS.search(b):
                problems.append("say what is not tested or not checked: %r" % b[:40])
    return problems


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    import os
    review = open(argv[1], encoding="utf-8").read()
    diff_path = argv[2] if len(argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "seeded.diff")
    problems = check_review(review, open(diff_path, encoding="utf-8").read())
    for p in problems:
        print("problem:", p)
    print("review accepted" if not problems else "review rejected")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
