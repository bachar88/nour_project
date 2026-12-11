"""BM25: keyword search, to run next to the embedding (semantic) search.

The embedding finds passages with a similar MEANING; BM25 finds passages that share the question's
WORDS, and gives more weight to rare words («القنوت», «المأموم») than to common ones («الصلاة»).
Each word adds  idf × tf·(k1+1) / (tf + k1·(1 − b + b·len/avg_len))  to a passage's score:
  idf     rare in the books → large; in almost every passage → close to 0
  tf      how often the word is in this passage (with diminishing returns, set by k1)
  len     long passages are penalised a little (set by b), so a long list does not win by size alone

Three ways to turn text into words (`stem`):
  "none"   the words as written (after removing diacritics and unifying alef forms)
  "light"  prefixes و/ف/ب/ك/ل + ال, common suffixes and the verb prefix ي/ت removed:
           «والسجود» → «سجود», «يسجد» → «سجد». Applied the same way to questions and books, so
           a word cut a little too much («تكبير» → «كبير») still matches itself.
  "root"   Arabic root (ISRI stemmer, needs `pip install nltk`): «يتنفل», «النوافل» → «نفل»
"""
from __future__ import annotations

import math
import re
from collections import Counter

from app.chunking import normalize_ar

STOPWORDS = set("""
من في على عن الى إلى ما ماذا بماذا لماذا هو هي هل كيف كم متى اين أين اي أي الذي التي الذين او أو ثم
ان إن أن لا لم لن قد كان كانت يكون تكون عند مع بين كل بعض هذا هذه ذلك تلك وهو وهي فهو فهي اذا إذا
ومن وما ولا شيء عليه عليها له لها به بها فيه فيها منه منها يجوز حكم
""".split())
PREFIXES = ("وبال", "وكال", "فبال", "وال", "فال", "بال", "كال", "لل", "ال")
SUFFIXES = ("هما", "كما", "ها", "هم", "هن", "كم", "نا", "ات", "ون", "ين", "ان", "ه", "ة", "ي")
_isri = None


def _root(word: str) -> str:
    global _isri
    if _isri is None:
        from nltk.stem.isri import ISRIStemmer   # imported only when "root" is used
        _isri = ISRIStemmer()
    return _isri.stem(word)


def _light(word: str) -> str:
    if len(word) > 3 and word[0] in "وف" and word[1:].startswith(("ال", "ب", "ل", "ك")):
        word = word[1:]
    for p in PREFIXES:
        if word.startswith(p) and len(word) - len(p) >= 2:
            word = word[len(p):]
            break
    for s in SUFFIXES:
        if word.endswith(s) and len(word) - len(s) >= 3:
            word = word[:-len(s)]
            break
    if len(word) >= 4 and word[0] in "يت":   # present-tense verb prefix: «يسجد» → «سجد»
        word = word[1:]
    return word


def tokenize(text: str, stem: str = "light") -> list[str]:
    text = normalize_ar(text).replace("ى", "ي")
    words = [w for w in re.findall(r"[ء-ي]+", text) if w not in STOPWORDS and len(w) > 1]
    if stem == "light":
        words = [_light(w) for w in words]
    elif stem == "root":
        words = [_root(w.replace("ة", "ه")) for w in words]
    elif stem != "none":
        raise ValueError(f"stem must be none, light or root, not {stem!r}")
    return [w for w in words if len(w) > 1]


class BM25:
    def __init__(self, texts: list[str], stem: str = "light", k1: float = 1.5, b: float = 0.75):
        self.stem, self.k1, self.b = stem, k1, b
        self.docs = [Counter(tokenize(t, stem)) for t in texts]
        self.lens = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lens) / max(len(self.lens), 1)
        df = Counter(w for d in self.docs for w in d)
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def scores(self, query: str) -> list[float]:
        """One score per text given to __init__ (0 = no word in common)."""
        q = set(tokenize(query, self.stem))
        out = []
        for d, ln in zip(self.docs, self.lens):
            s = 0.0
            for w in q:
                tf = d.get(w)
                if tf:
                    s += self.idf[w] * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * ln / self.avg))
            out.append(s)
        return out


def rrf(*rankings: list[int], k: int = 60, weights: list[float] | None = None) -> list[int]:
    """Reciprocal rank fusion: merge several rankings (lists of doc indexes, best first).
    Each list gives a document weight/(k + rank) points; the points are added. k=60 is the usual value:
    being 1st instead of 2nd matters, but a document ranked well by BOTH lists wins.
    weights: how much each list counts (default 1 each); e.g. [1, 0.5] = the 2nd list counts half."""
    weights = weights or [1.0] * len(rankings)
    points: dict[int, float] = {}
    for ranking, w in zip(rankings, weights):
        for rank, doc in enumerate(ranking, 1):
            points[doc] = points.get(doc, 0.0) + w / (k + rank)
    return sorted(points, key=lambda d: -points[d])
