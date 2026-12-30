"""Search again: the labelled two-way search, one question at a time, for the self-checking agent."""

import threading

import pandas as pd
from fastembed import TextEmbedding

from .embed import CACHE, MODEL, QUESTION_PREFIX
from .keywords import KeywordEncoder
from .passages import make_passages
from .store import PassageStore


class Searcher:
    """Uses the collection that scripts/find_pages.py stored. Taken-out pages are not in it."""

    def __init__(self, collection: str, pages: pd.DataFrame, hidden: set[str]):
        passages = [p for p in make_passages(pages, labelled=True) if p.page_id not in hidden]
        self.words = KeywordEncoder([p.text for p in passages])
        self.store = PassageStore(collection)
        stored = self.store.client.count(collection, exact=True).count
        if stored != len(passages):
            raise RuntimeError(f"{collection} holds {stored} passages, expected {len(passages)}.")
        self.model = TextEmbedding(MODEL, threads=1, cache_dir=str(CACHE / "model"))
        self._lock = threading.Lock()

    def __call__(self, query: str) -> list[str]:
        with self._lock:
            meaning = next(iter(self.model.embed([QUESTION_PREFIX + query]))).tolist()
        request = self.store.request("two_way", meaning, self.words.question(query))
        return self.store.search_pages([request])[0]
