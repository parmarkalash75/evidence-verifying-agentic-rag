"""Everything that talks to Qdrant, the vector database."""

import numpy as np
from qdrant_client import QdrantClient, models

from .passages import Passage

URL = "http://127.0.0.1:6333"
DEPTH = 100  # passages taken from each kind of search before combining
# Rank fusion gives each passage 1 / (60 + its place, counted from 1) from each search.
# Qdrant counts places from 0, so 61 here is the usual 60.
FUSION_K = 61


class PassageStore:
    def __init__(self, name: str, client: QdrantClient | None = None):
        self.name = name
        self.client = client or QdrantClient(url=URL, timeout=120)

    def build(self, passages: list[Passage], meaning: np.ndarray, sparse: dict[str, list]) -> None:
        """Replace this collection. `sparse` maps a keyword method's name to its vectors."""
        if self.client.collection_exists(self.name):
            self.client.delete_collection(self.name)
        self.client.create_collection(
            self.name,
            vectors_config={
                "meaning": models.VectorParams(
                    size=meaning.shape[1], distance=models.Distance.COSINE
                )
            },
            sparse_vectors_config={
                key: models.SparseVectorParams(modifier=models.Modifier.IDF) for key in sparse
            },
        )
        step = 500
        for s in range(0, len(passages), step):
            self.client.upsert(
                self.name,
                wait=True,
                points=[
                    models.PointStruct(
                        id=i,
                        payload={"page_id": passages[i].page_id, "text": passages[i].text},
                        vector={
                            "meaning": meaning[i].tolist(),
                            **{key: vectors[i] for key, vectors in sparse.items()},
                        },
                    )
                    for i in range(s, min(s + step, len(passages)))
                ],
            )

    def request(self, method: str, meaning=None, keyword=None, key: str = "words"):
        """Build one search: 'meaning', 'keyword' or 'two_way'."""
        exact = models.SearchParams(exact=True)  # check every passage; no approximate shortcuts
        by_meaning = {"query": meaning, "using": "meaning", "limit": DEPTH, "params": exact}
        by_word = {"query": keyword, "using": key, "limit": DEPTH}
        payload = {"with_payload": ["page_id"]}
        if method == "meaning":
            return models.QueryRequest(**by_meaning, **payload)
        if method == "keyword":
            return models.QueryRequest(**by_word, **payload)
        if method == "two_way":
            return models.QueryRequest(
                prefetch=[models.Prefetch(**by_meaning), models.Prefetch(**by_word)],
                query=models.RrfQuery(rrf=models.Rrf(k=FUSION_K)),
                limit=2 * DEPTH,
                **payload,
            )
        raise ValueError(f"Unknown search method: {method}")

    def search_pages(self, requests: list) -> list[list[str]]:
        """Run searches in batches. Each result is a list of page ids, best first, no repeats."""
        results = []
        for s in range(0, len(requests), 50):
            for r in self.client.query_batch_points(self.name, requests=requests[s : s + 50]):
                results.append(list(dict.fromkeys(p.payload["page_id"] for p in r.points)))
        return results
