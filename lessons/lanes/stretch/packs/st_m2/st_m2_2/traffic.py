"""Synthetic labeled support traffic for ST-2.2. Deterministic, no real customers.

Four routes: billing, technical, refund, general. Each message mixes route words, shared filler
and (for a share of messages) a word from another route, so classes overlap the way real traffic does.
Exact duplicates are included on purpose: a split that ignores them leaks test data into training.
"""
import random

ROUTES = ["billing", "technical", "refund", "general"]

WORDS = {
    "billing": ["invoice", "charged", "payment", "statement", "subscription", "card", "receipt", "twice", "billing"],
    "technical": ["error", "crash", "login", "timeout", "install", "update", "bug", "freezes", "password"],
    "refund": ["refund", "return", "money", "back", "cancel", "reimburse", "damaged", "wrong", "item"],
    "general": ["hours", "contact", "address", "info", "question", "store", "opening", "help", "where"],
}
FILLER = ["my", "the", "please", "i", "have", "a", "with", "about", "again", "today", "is", "not", "can", "you", "it"]


def make_traffic(n_per_route=150, seed=7, noise=0.5, duplicates=6):
    rng = random.Random(seed)
    rows = []
    for route in ROUTES:
        for _ in range(n_per_route):
            words = [rng.choice(WORDS[route]) for _ in range(rng.randint(1, 2))]
            if rng.random() < noise:
                for _ in range(1):
                    other = rng.choice([r for r in ROUTES if r != route])
                    words.append(rng.choice(WORDS[other]))
            words += [rng.choice(FILLER) for _ in range(rng.randint(2, 5))]
            rng.shuffle(words)
            rows.append({"text": " ".join(words), "route": route})
    rows += [dict(rng.choice(rows)) for _ in range(duplicates)]  # exact duplicates
    rng.shuffle(rows)
    return rows
