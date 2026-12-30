"""Repeat the search comparison on the 6,251 train questions, which no version was chosen on.

Several questions share a page, so they are not fully independent. The ranges here resample
whole pages (each with all its questions), which is the more cautious method.
Run scripts/benchmark.py first: this reuses the collections it stores in Qdrant.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from benchmark import COLLECTIONS, stock_vectors
from fastembed import SparseTextEmbedding

from ragsearch.data import load_pages, load_questions
from ragsearch.embed import CACHE, embed_questions
from ragsearch.evaluate import page_interval, rank_of, top
from ragsearch.keywords import KeywordEncoder
from ragsearch.passages import make_passages
from ragsearch.store import PassageStore


def main():
    pages, questions = load_pages(), load_questions("train")
    asked, answers = questions.question.tolist(), questions.context_id.tolist()
    meaning = [v.tolist() for v in embed_questions(asked)]
    stock = SparseTextEmbedding("Qdrant/bm25", cache_dir=str(CACHE / "model"))
    asked_stock = stock_vectors(stock.query_embed, asked)
    ranks = {}
    for name, (labelled, whole) in COLLECTIONS.items():
        encoder = KeywordEncoder([p.text for p in make_passages(pages, labelled, whole)])
        asked_words = [encoder.question(q) for q in asked]
        store = PassageStore(name.replace(", ", "_").replace(" ", "_"))
        for method, key in (
            ("meaning", "words"),
            ("keyword", "words"),
            ("two_way", "words"),
            ("keyword", "stock"),
            ("two_way", "stock"),
        ):
            keyword = asked_words if key == "words" else asked_stock
            found = store.search_pages(
                [store.request(method, m, w, key) for m, w in zip(meaning, keyword)]
            )
            version = f"{name} | {method}" + (" (stock words)" if key == "stock" else "")
            ranks[version] = np.array([rank_of(a, f) for a, f in zip(answers, found)])
    print(len(asked), "questions on", len(set(answers)), "pages")
    rows = []
    for version, r in ranks.items():
        low, high = page_interval(r <= 3, answers)
        rows.append(
            {
                "version": version,
                "top1": round(top(r, 1), 1),
                "top3": round(top(r, 3), 1),
                "top3_low": round(low, 1),
                "top3_high": round(high, 1),
            }
        )
    table = pd.DataFrame(rows)
    table.to_csv(Path("results/train_6251.csv"), index=False)
    pd.DataFrame({"id": questions.id, "page": answers, **ranks}).to_csv(
        "results/train_6251_ranks.csv", index=False
    )
    print(table.to_string(index=False))
    L, T = "labelled", "labelled, tables whole"
    S = " (stock words)"
    for new, old in (
        (f"{L} | meaning", "plain | meaning"),
        (f"{L} | keyword", f"{L} | two_way"),
        (f"{L} | keyword{S}", f"{L} | two_way{S}"),
        (f"{T} | keyword", f"{T} | two_way"),
        (f"{T} | keyword{S}", f"{T} | two_way{S}"),
        (f"{T} | two_way", f"{L} | two_way"),
        (f"{T} | two_way{S}", f"{L} | two_way{S}"),
    ):
        d = (ranks[new] <= 3).astype(float) - (ranks[old] <= 3)
        low, high = page_interval(d, answers)
        print(f"{new} minus {old}: {d.mean() * 100:+.1f} ({low:+.1f} to {high:+.1f})")


if __name__ == "__main__":
    main()
