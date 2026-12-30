"""Store every report page in Qdrant for the service. Costs nothing.

Usage: python scripts/build_index.py     (needs Qdrant; does nothing if the pages are there)
The first run downloads the pages and embeds about 13,000 passages, roughly 10 minutes on 4 cores.
"""

import os

from fastembed import TextEmbedding

from ragsearch import store
from ragsearch.data import load_pages
from ragsearch.embed import CACHE, MODEL, embed_passages
from ragsearch.keywords import KeywordEncoder
from ragsearch.passages import make_passages
from ragsearch.service.engine import COLLECTION


def main() -> None:
    store.URL = os.environ.get("QDRANT_URL") or store.URL
    passages = make_passages(load_pages(), labelled=True)
    TextEmbedding(MODEL, cache_dir=str(CACHE / "model"))  # the service needs the model as well
    kept = store.PassageStore(COLLECTION)
    there = kept.client.collection_exists(COLLECTION)
    if there and kept.client.count(COLLECTION, exact=True).count == len(passages):
        print(f"{COLLECTION}: {len(passages)} passages already stored")
        return
    texts = [p.text for p in passages]
    kept.build(passages, embed_passages(texts), {"words": KeywordEncoder(texts).passages()})
    print(f"{COLLECTION}: {len(passages)} passages stored")


if __name__ == "__main__":
    main()
