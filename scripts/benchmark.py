"""Score every search version on the 883 practice questions and save the results.

Usage: python scripts/benchmark.py            (needs Qdrant: docker compose up -d)
"""

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from fastembed import SparseTextEmbedding
from qdrant_client.models import SparseVector

from ragsearch.data import REVISION, load_pages, load_questions
from ragsearch.embed import CACHE, MODEL, embed_passages, embed_questions
from ragsearch.evaluate import gain, interval, mrr, rank_of, top
from ragsearch.keywords import KeywordEncoder
from ragsearch.passages import make_passages
from ragsearch.store import PassageStore

OUT = Path("results")
# name -> (labelled, whole tables)
COLLECTIONS = {
    "plain": (False, False),
    "labelled": (True, False),
    "labelled, tables whole": (True, True),
}


def stock_vectors(encode, texts):
    return [
        SparseVector(indices=v.indices.tolist(), values=v.values.tolist()) for v in encode(texts)
    ]


def main():
    pages, questions = load_pages(), load_questions("dev")
    asked, answers = questions.question.tolist(), questions.context_id.tolist()
    asked_meaning = embed_questions(asked)
    # Qdrant's own ready-made word search: drops common words and trims word endings.
    stock = SparseTextEmbedding("Qdrant/bm25", cache_dir=str(CACHE / "model"))
    asked_stock = stock_vectors(stock.query_embed, asked)
    ranks, seconds = {}, {}
    for name, (labelled, whole) in COLLECTIONS.items():
        passages = make_passages(pages, labelled, whole)
        texts = [p.text for p in passages]
        words = KeywordEncoder(texts)
        asked_words = [words.question(q) for q in asked]
        store = PassageStore(name.replace(", ", "_").replace(" ", "_"))
        sparse = {"words": words.passages(), "stock": stock_vectors(stock.embed, texts)}
        store.build(passages, embed_passages(texts), sparse)
        print(name, len(passages), "passages stored", flush=True)
        for method, key in (
            ("meaning", "words"),
            ("keyword", "words"),
            ("two_way", "words"),
            ("keyword", "stock"),
            ("two_way", "stock"),
        ):
            keyword = asked_words if key == "words" else asked_stock
            requests = [
                store.request(method, m.tolist(), w, key) for m, w in zip(asked_meaning, keyword)
            ]
            version = f"{name} | {method}" + (" (stock words)" if key == "stock" else "")
            start = time.time()
            found = store.search_pages(requests)
            seconds[version] = time.time() - start
            ranks[version] = np.array([rank_of(a, f) for a, f in zip(answers, found)])

    rows = []
    for version, r in ranks.items():
        low, high = interval(r <= 3)
        row = {"version": version} | {f"top{k}": round(top(r, k), 1) for k in (1, 3, 5, 10)}
        row |= {"top3_low": round(low, 1), "top3_high": round(high, 1), "mrr": round(mrr(r), 3)}
        for label, base in (("basic", "plain | meaning"), ("labelled", "labelled | meaning")):
            g = [round(x, 1) for x in gain(r, ranks[base])]
            row[f"gain_vs_{label}"] = f"{g[0]:+} ({g[1]:+} to {g[2]:+})"
        row["ms_per_question"] = round(seconds[version] / len(asked) * 1000, 1)
        rows.append(row)
    table = pd.DataFrame(rows)
    OUT.mkdir(exist_ok=True)
    table.to_csv(OUT / "practice_883.csv", index=False)
    pd.DataFrame({"id": questions.id, **ranks}).to_csv(OUT / "practice_883_ranks.csv", index=False)
    about = {"dataset_revision": REVISION, "model": MODEL, "questions": len(asked)}
    (OUT / "about.json").write_text(json.dumps(about, indent=2))
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
