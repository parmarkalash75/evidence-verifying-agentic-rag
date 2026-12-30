"""Exact-word search weights (BM25), stored as sparse vectors: word number -> weight.

A word counts more when a passage repeats it, with diminishing returns (K1), and less when
the passage is long (B). Qdrant multiplies in the last ingredient itself: rare words matter more.
"""

import re
from collections import Counter

from qdrant_client.models import SparseVector

K1, B = 1.5, 0.75
_WORD = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")


def words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


class KeywordEncoder:
    def __init__(self, texts: list[str]):
        self.counts = [Counter(words(t)) for t in texts]
        self.vocabulary: dict[str, int] = {}
        for count in self.counts:
            for word in count:
                self.vocabulary.setdefault(word, len(self.vocabulary))
        self.average = sum(map(Counter.total, self.counts)) / len(texts)

    def passages(self) -> list[SparseVector]:
        return [self._passage(count) for count in self.counts]

    def _passage(self, count: Counter) -> SparseVector:
        penalty = K1 * (1 - B + B * count.total() / self.average)
        return SparseVector(
            indices=[self.vocabulary[w] for w in count],
            values=[n * (K1 + 1) / (n + penalty) for n in count.values()],
        )

    def question(self, text: str) -> SparseVector:
        count = Counter(w for w in words(text) if w in self.vocabulary)
        return SparseVector(
            indices=[self.vocabulary[w] for w in count], values=[float(n) for n in count.values()]
        )
