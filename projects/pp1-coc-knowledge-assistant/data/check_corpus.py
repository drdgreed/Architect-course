#!/usr/bin/env python3
"""Consistency check for the PP-1 synthetic corpus and golden set.

Standard library only (Python 3.9). Run from anywhere:

    python3 data/check_corpus.py

Exit code 0 when every check passes, 1 otherwise.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORPUS = HERE / "corpus"
GOLDEN = HERE.parent / "eval" / "golden.jsonl"
CORPUS_MD = HERE / "CORPUS.md"

MIN_DOCS = 50
MIN_GOLDEN = 40
MIN_UNANSWERABLE = 8
MIN_ADVERSARIAL = 4
MIN_NEAR_DUPLICATES = 3
HW13_COUNT = 10
CATEGORIES = {"single-fact", "multi-document", "conflict", "outdated",
              "unanswerable", "escalation", "adversarial"}
REQUIRED_FM = ("id", "title", "effective_date")
REF_FM = ("supersedes", "superseded_by", "amends", "near_duplicate_of")
REF_GOLDEN = ("supporting_doc_ids", "alt_doc_ids", "related_doc_ids",
              "adversarial_doc_ids", "stale_doc_ids", "conflicting_doc_ids")
GOLDEN_REQUIRED = ("id", "question", "expected_answer", "supporting_doc_ids",
                   "answerable", "category")

errors = []


def err(msg):
    errors.append(msg)


def parse_front_matter(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        err("%s: missing front matter" % path.name)
        return None, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            err("%s: bad front matter line %r" % (path.name, line))
            continue
        k, v = line.split(":", 1)
        fm[k.strip()] = v.strip()
    return fm, text[m.end():]


def parse_date(value, where):
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        err("%s: date does not parse: %r" % (where, value))
        return None


def check_docs():
    docs = {}
    files = sorted(CORPUS.glob("*.md"))
    for path in files:
        fm, body = parse_front_matter(path)
        if fm is None:
            continue
        for key in REQUIRED_FM:
            if not fm.get(key):
                err("%s: missing front matter field %s" % (path.name, key))
        doc_id = fm.get("id", "")
        if doc_id != path.stem:
            err("%s: id %r does not match file name" % (path.name, doc_id))
        if doc_id in docs:
            err("duplicate id %s" % doc_id)
        docs[doc_id] = fm
        parse_date(fm.get("effective_date"), path.name)
        if fm.get("expires"):
            parse_date(fm["expires"], path.name + " expires")
        if not body.strip():
            err("%s: empty body" % path.name)
    for doc_id, fm in docs.items():
        for key in REF_FM:
            ref = fm.get(key)
            if ref and ref not in docs:
                err("%s: %s points to unknown id %s" % (doc_id, key, ref))
    # amended or superseded documents must be older than the document that changes them
    for doc_id, fm in docs.items():
        for key in ("amends", "supersedes"):
            ref = fm.get(key)
            if ref in docs:
                new = parse_date(fm["effective_date"], doc_id)
                old = parse_date(docs[ref]["effective_date"], ref)
                if new and old and new <= old:
                    err("%s %s %s but is not newer" % (doc_id, key, ref))
    return docs


def check_golden(docs):
    items = []
    seen = set()
    for n, line in enumerate(GOLDEN.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError as exc:
            err("golden line %d: invalid JSON (%s)" % (n, exc))
            continue
        items.append(item)
        for key in GOLDEN_REQUIRED:
            if key not in item:
                err("golden line %d: missing %s" % (n, key))
        gid = item.get("id")
        if gid in seen:
            err("golden: duplicate id %s" % gid)
        seen.add(gid)
        if item.get("category") not in CATEGORIES:
            err("golden %s: bad category %r" % (gid, item.get("category")))
        if not isinstance(item.get("answerable"), bool):
            err("golden %s: answerable must be a boolean" % gid)
        for key in REF_GOLDEN:
            for ref in item.get(key, []):
                if ref not in docs:
                    err("golden %s: %s references unknown id %s" % (gid, key, ref))
        if item.get("answerable") and item.get("category") not in ("adversarial",) \
                and not item.get("supporting_doc_ids"):
            err("golden %s: answerable item has no supporting_doc_ids" % gid)
        if item.get("category") == "unanswerable" and (
                item.get("answerable") or item.get("supporting_doc_ids")):
            err("golden %s: unanswerable item must be answerable=false with no supporting ids" % gid)
    return items


def check_hw13(items):
    golden_ids = {i.get("id") for i in items}
    rows = []
    if not CORPUS_MD.exists():
        err("CORPUS.md is missing")
        return 0
    for line in CORPUS_MD.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*Q(\d+)\s*\|\s*(g\d+)\s*\|.*\|\s*([a-z0-9\-, ]+?)\s*\|\s*$", line)
        if m:
            rows.append((m.group(2), [x.strip() for x in m.group(3).split(",")]))
    if len(rows) != HW13_COUNT:
        err("CORPUS.md lists %d HW-1.3 questions, expected %d" % (len(rows), HW13_COUNT))
    by_id = {i["id"]: i for i in items if "id" in i}
    docs = {p.stem for p in CORPUS.glob("*.md")}
    for gid, cites in rows:
        if gid not in golden_ids:
            err("CORPUS.md HW-1.3 row references unknown golden id %s" % gid)
            continue
        for c in cites:
            if c not in docs:
                err("CORPUS.md HW-1.3 %s cites unknown doc %s" % (gid, c))
        if set(cites) != set(by_id[gid].get("supporting_doc_ids", [])):
            err("CORPUS.md HW-1.3 %s citations differ from golden supporting_doc_ids" % gid)
    return len(rows)


def main():
    docs = check_docs()
    items = check_golden(docs)
    hw = check_hw13(items)
    cats = {}
    for i in items:
        cats[i.get("category")] = cats.get(i.get("category"), 0) + 1
    near = sum(1 for fm in docs.values() if fm.get("near_duplicate_of"))
    if len(docs) < MIN_DOCS:
        err("only %d documents, need %d" % (len(docs), MIN_DOCS))
    if len(items) < MIN_GOLDEN:
        err("only %d golden items, need %d" % (len(items), MIN_GOLDEN))
    if cats.get("unanswerable", 0) < MIN_UNANSWERABLE:
        err("only %d unanswerable items, need %d" % (cats.get("unanswerable", 0), MIN_UNANSWERABLE))
    if cats.get("adversarial", 0) < MIN_ADVERSARIAL:
        err("only %d adversarial items, need %d" % (cats.get("adversarial", 0), MIN_ADVERSARIAL))
    for c in CATEGORIES:
        if not cats.get(c):
            err("category %s has no items" % c)
    if near < MIN_NEAR_DUPLICATES:
        err("only %d near-duplicate documents, need %d" % (near, MIN_NEAR_DUPLICATES))
    if not any(fm.get("status") in ("superseded", "expired") for fm in docs.values()):
        err("no outdated documents present")
    print("documents: %d  golden items: %d  near-duplicates: %d  HW-1.3 rows: %d"
          % (len(docs), len(items), near, hw))
    print("categories: " + ", ".join("%s=%d" % kv for kv in sorted(cats.items())))
    if errors:
        print("FAILED with %d problem(s):" % len(errors))
        for e in errors:
            print("  - " + e)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
