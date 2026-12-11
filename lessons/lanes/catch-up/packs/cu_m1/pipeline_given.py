"""Provided, not an exercise. A tiny RAG pipeline you read in CU-1.5: ingest, chunk, embed, store, retrieve.

It is self-contained (no imports from your own work) so the tests for CU-1.5 can use it as a fixed
backdrop. The stages are the same ones the PP-1 reference modules implement at larger size.
"""
import math
import os


def ingest(directory):
    """Stage 1, ingest: {file name: text} for every .md file, sorted by name."""
    out = {}
    for name in sorted(os.listdir(directory)):
        if name.endswith(".md"):
            with open(os.path.join(directory, name), encoding="utf-8") as f:
                out[name] = f.read()
    return out


def chunk(name, text):
    """Stage 2, chunk: one chunk per '## ' section. Each chunk is {source, section, text}."""
    chunks, heading, lines = [], "", []
    for line in text.splitlines() + ["## "]:
        if line.startswith("## "):
            body = "\n".join(lines).strip()
            if body and not heading:
                heading = "Introduction"  # text before the first '## ' is kept, like split_sections does
            if heading and body:
                chunks.append({"source": name, "section": heading, "text": body})
            heading, lines = line[3:].strip(), []
        elif not line.startswith("# "):
            lines.append(line)
    return chunks


def _cos(a, b):
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return 0.0 if na == 0 or nb == 0 else sum(x * y for x, y in zip(a, b)) / (na * nb)


def build_index(docs, embed_fn):
    """Stages 2 to 4, chunk, embed, store: a list of {chunk, vec}. The 'store' here is just a list."""
    chunks = [c for name, text in docs.items() for c in chunk(name, text)]
    vecs = embed_fn(["%s. %s" % (c["section"], c["text"]) for c in chunks])
    return [{"chunk": c, "vec": v} for c, v in zip(chunks, vecs)]


def retrieve(index, question, embed_fn, k=3):
    """Stage 5, retrieve: the k best chunks by cosine, each a dict with source, section, text, score."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 0:
        raise ValueError("k must be a whole number, zero or more")
    q = embed_fn([question])[0]
    scored = sorted(((_cos(q, e["vec"]), e["chunk"]["source"], e["chunk"]["section"], e["chunk"])
                     for e in index), key=lambda t: (-t[0], t[1], t[2]))
    return [dict(c, score=round(s, 4)) for s, _, _, c in scored[:k]]
