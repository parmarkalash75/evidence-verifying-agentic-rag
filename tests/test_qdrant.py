"""These run against the real Qdrant server, in a throwaway collection."""

import uuid

import numpy as np
import pytest
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import ResponseHandlingException

from ragsearch.keywords import KeywordEncoder
from ragsearch.passages import Passage
from ragsearch.store import URL, PassageStore

pytestmark = pytest.mark.qdrant
TEXTS = ["cash was 5", "cash cash debt was 7", "revenue grew", "oil revenue fell in 2008"]
VECTORS = np.array([[1, 0, 0], [0.9, 0.1, 0], [0, 1, 0], [0, 0, 1]], dtype="float32")


@pytest.fixture(scope="module")
def store():
    client = QdrantClient(url=URL)
    try:
        client.get_collections()
    except ResponseHandlingException:
        pytest.skip("Qdrant is not running: docker compose up -d")
    store = PassageStore(f"test_{uuid.uuid4().hex}", client)
    store.encoder = KeywordEncoder(TEXTS)
    pages = ["p1", "p1", "p2", "p3"]
    store.build(
        [Passage(p, t) for p, t in zip(pages, TEXTS)], VECTORS, {"words": store.encoder.passages()}
    )
    yield store
    client.delete_collection(store.name)


def test_meaning_order_and_one_entry_per_page(store):
    found = store.search_pages([store.request("meaning", meaning=[1.0, 0.2, 0.0])])[0]
    assert found == ["p1", "p2", "p3"]


def test_keyword_finds_the_only_match(store):
    query = store.encoder.question("oil in 2008")
    assert store.search_pages([store.request("keyword", keyword=query)])[0] == ["p3"]


def test_two_way_matches_fusion_done_by_hand(store):
    vector, query = [0.2, 1.0, 0.0], store.encoder.question("oil revenue")

    def ask(method):
        request = store.request(method, vector, query)
        return store.client.query_batch_points(store.name, requests=[request])[0].points

    expected: dict[int, float] = {}
    for method in ("meaning", "keyword"):
        for place, point in enumerate(ask(method), start=1):
            expected[point.id] = expected.get(point.id, 0) + 1 / (60 + place)
    got = {p.id: p.score for p in ask("two_way")}
    assert got == pytest.approx(expected, abs=1e-6)


def test_unknown_method_is_refused(store):
    with pytest.raises(ValueError):
        store.request("magic")
