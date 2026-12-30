"""Turn text into embeddings: lists of 384 numbers that capture meaning."""

import hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

MODEL = "snowflake/snowflake-arctic-embed-xs"
DIMENSIONS = 384
QUESTION_PREFIX = "Represent this sentence for searching relevant passages: "
CACHE = Path("cache")


def _embed_batch(texts: list[str]) -> np.ndarray:
    model = TextEmbedding(MODEL, threads=1, cache_dir=str(CACHE / "model"))
    return np.array(list(model.embed(texts, batch_size=16)), dtype="float32")


def cache_path(texts: list[str]) -> Path:
    """The file name depends on the model and the exact texts, so a change is never missed."""
    digest = hashlib.sha256("\x00".join([MODEL, *texts]).encode()).hexdigest()[:20]
    return CACHE / f"{digest}.npy"


def embed_passages(texts: list[str], workers: int = 4) -> np.ndarray:
    path = cache_path(texts)
    if path.exists():
        return np.load(path)
    # Similar lengths together means less padding, and dealing them out balances the workers.
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    shares = [order[w::workers] for w in range(workers)]
    vectors = np.zeros((len(texts), DIMENSIONS), dtype="float32")
    with ProcessPoolExecutor(workers) as pool:
        batches = pool.map(_embed_batch, [[texts[i] for i in share] for share in shares])
        for share, batch in zip(shares, batches):
            if share:
                vectors[share] = batch
    path.parent.mkdir(exist_ok=True)
    np.save(path, vectors)
    return vectors


def embed_questions(questions: list[str]) -> np.ndarray:
    """This model expects a short instruction in front of questions, but not passages."""
    return embed_passages([QUESTION_PREFIX + q for q in questions])
