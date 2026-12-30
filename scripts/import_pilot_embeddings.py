"""Reuse the pilot repeat's embeddings, but only after proving they are interchangeable.

1. The rebuilt passages must be word for word the pilot's passages.
2. A random sample embedded afresh must give the same numbers.
Usage: python scripts/import_pilot_embeddings.py PILOT_DATA_FOLDER
"""

import pickle
import sys
from pathlib import Path

import numpy as np

from ragsearch.data import load_pages
from ragsearch.embed import _embed_batch, cache_path
from ragsearch.passages import make_passages

folder = Path(sys.argv[1])
pages = load_pages()
for name, labelled in (("plain", False), ("head", True)):
    passages = make_passages(pages, labelled)
    pilot = pickle.loads((folder / f"c_{name}.pkl").read_bytes())
    assert [(p.page_id, p.text) for p in passages] == pilot, "passages differ from the pilot"
    vectors = np.load(folder / f"e_{name}.npy")
    texts = [p.text for p in passages]
    sample = np.random.default_rng(7).choice(len(texts), 200, replace=False)
    fresh = _embed_batch([texts[i] for i in sample])
    similarity = (fresh * vectors[sample]).sum(axis=1)
    print(name, len(texts), "passages identical; lowest similarity of 200:", similarity.min())
    assert similarity.min() > 0.9999
    cache_path(texts).parent.mkdir(exist_ok=True)
    np.save(cache_path(texts), vectors)
