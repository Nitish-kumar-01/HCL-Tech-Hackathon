"""retrieval/search.py - dependency-free BM25 search over pre-authorized units only."""

import math
import re
from collections import Counter

STOP = set(
    "a an the of to for and or in on is are be by with what how do does can i my me we our it this that as at from".split()
)


def stem(w: str) -> str:
    """Apply lightweight suffix stripping so word forms match reliably."""
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            w = w[: -len(suf)]
            break
    return w[:-1] if len(w) > 4 and w.endswith("e") else w


def tokens(s: str) -> list[str]:
    """Tokenize and stem lowercase alphanumeric words, removing stopwords."""
    return [stem(w) for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP]


class BM25:
    """Okapi BM25 ranker built per-request solely on authorized unit text."""

    def __init__(self, docs: dict[str, str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.tf = {k: Counter(tokens(v)) for k, v in docs.items()}
        self.len = {k: sum(c.values()) for k, c in self.tf.items()}
        self.avg = (sum(self.len.values()) / max(len(docs), 1)) or 1.0
        df = Counter(t for c in self.tf.values() for t in c)
        n = len(docs)
        self.idf = {t: max(0.25, math.log(1 + (n - d + 0.5) / (d + 0.5))) for t, d in df.items()}

    def search(self, query: str, k: int = 5) -> list[tuple[str, float]]:
        """Return top-k `(uid, score)` pairs with positive BM25 score."""
        q, out = tokens(query), []
        for key, tf in self.tf.items():
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    denom = f + self.k1 * (1 - self.b + self.b * self.len[key] / self.avg)
                    s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / denom
            if s > 0:
                out.append((key, round(s, 3)))
        return sorted(out, key=lambda x: -x[1])[:k]


def filter_hits(
    ranked: list[tuple[str, float]],
    min_score: float = 2.0,
    ratio: float = 0.45,
    doc_count: int = 37,
) -> list[tuple[str, float]]:
    """Keep only hits meeting both the score floor (scaled for small authorized sets) and top-hit ratio."""
    if not ranked:
        return []
    effective_min = min_score if doc_count >= 10 else max(0.35, round(0.55 * math.log1p(doc_count), 2))
    top = ranked[0][1]
    return [(uid, sc) for uid, sc in ranked if sc >= effective_min and sc >= ratio * top]
