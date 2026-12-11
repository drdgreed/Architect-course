"""Provided helper, not an exercise. An offline toy embedder in the pattern of lessons/m1_3/tests/conftest.py.

It hashes normalised words into a fixed-size vector and folds a few synonyms together. It is NOT a real
embedding model. Anthropic does not offer one; a real build calls a provider through the same embed_fn seam
(https://platform.claude.com/docs/en/build-with-claude/embeddings).
"""
import hashlib

SYNONYMS = {"reimbursement": "refund", "reimbursed": "refund", "money": "refund", "back": "refund",
            "bigger": "large", "big": "large", "plan": "installment", "payments": "installment"}
STOP = {"the", "a", "an", "of", "to", "is", "are", "do", "does", "can", "i", "for", "on", "in", "my", "how",
        "there", "and", "it", "be", "we", "with", "get"}
DIM = 128


def norm(word):
    word = word.lower().strip(".,:;!?()$#'\"")
    singular = word[:-1] if len(word) > 4 and word.endswith("s") else word
    return SYNONYMS.get(word) or SYNONYMS.get(singular) or singular


def toy_embed(texts):
    out = []
    for t in texts:
        vec = [0.0] * DIM
        for raw in t.split():
            w = norm(raw)
            if not w or w in STOP:
                continue
            vec[int(hashlib.md5(w.encode()).hexdigest(), 16) % DIM] += 1.0
        out.append(vec)
    return out
