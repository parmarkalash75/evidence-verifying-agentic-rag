"""Find the top three pages for each question, for the simpler versions.

Usage: python scripts/find_pages.py [practice|development|confirm|final]     (needs Qdrant: docker compose up -d)
Writes results/<name>_pages.csv. No AI model is paid for here. Reranking runs on practice and final.
"""

import sys

import numpy as np
import pandas as pd
from fastembed.rerank.cross_encoder import TextCrossEncoder

from ragsearch.data import load_pages, load_set
from ragsearch.embed import CACHE, embed_passages, embed_questions
from ragsearch.keywords import KeywordEncoder
from ragsearch.passages import make_passages
from ragsearch.store import PassageStore

RERANKER = "Xenova/ms-marco-MiniLM-L-6-v2"
RERANK_DEPTH = 30  # passages, as in the pilot
KEEP = 3


def read(which: str) -> pd.DataFrame:
    return load_set("final") if which == "final" else pd.read_csv(f"questions/{which}.csv")


def main(which: str):
    pages, questions = load_pages(), read(which)
    hidden = set(pd.read_csv(f"questions/{which}_hidden_pages.csv").page)
    asked = questions.question.tolist()
    asked_meaning = embed_questions(asked)
    found = {}
    for name, labelled in (("plain", False), ("labelled", True)):
        everything = make_passages(pages, labelled)
        vectors = embed_passages([p.text for p in everything])
        keep = [i for i, p in enumerate(everything) if p.page_id not in hidden]
        passages = [everything[i] for i in keep]
        texts = [p.text for p in passages]
        words = KeywordEncoder(texts)
        store = PassageStore(f"{which}_{name}")
        store.build(passages, vectors[keep], {"words": words.passages()})
        print(f"{name}: {len(passages)} of {len(everything)} passages stored", flush=True)

        def search(method, store=store, words=words):
            return [
                store.request(method, m.tolist(), words.question(q))
                for m, q in zip(asked_meaning, asked)
            ]

        if not labelled:
            found["basic"] = store.search_pages(search("meaning"))
            continue
        found["labels"] = store.search_pages(search("meaning"))
        found["two_way"] = store.search_pages(search("two_way"))
        if which not in ("practice", "final"):
            continue
        reranker = TextCrossEncoder(RERANKER, cache_dir=str(CACHE / "model"))
        found["rerank"] = []
        for q, r in zip(asked, search("two_way")):
            hits = store.client.query_batch_points(store.name, requests=[r])[0].points
            hits = [h.id for h in hits[:RERANK_DEPTH]]
            scores = np.array(list(reranker.rerank(q, [texts[i] for i in hits])))
            best = [passages[hits[i]].page_id for i in np.argsort(-scores, kind="stable")]
            found["rerank"].append(list(dict.fromkeys(best)))
    table = pd.DataFrame({"id": questions.id})
    for version, results in found.items():
        assert not hidden & {p for r in results for p in r}
        table[version] = [";".join(r[:KEEP]) for r in results]
        good = [a in r[:KEEP] for a, r in zip(questions.answer_page, results)]
        print(version, f"right page in top 3: {np.mean(np.array(good)[questions.answerable]):.1%}")
    table["right_page"] = questions.answer_page.where(questions.answerable, "")
    table.to_csv(f"results/{which}_pages.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "practice")
