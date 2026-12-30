"""Download the five annual reports behind the company memos. Free, no AI is called.

Usage: python scripts/get_reports.py     Writes reports/<company>.txt, about 3 MB in all.

The texts are not kept in this repository. They come from the KL3M EDGAR 10-K dataset (ALEA
Institute, CC BY 4.0), which stores each filing as numbers that a tokenizer turns back into text.
Only the parts of the dataset that hold these filings are read. Each file is checked against the
fingerprint of the copy the memos were made from.
"""

import hashlib
from concurrent.futures import ThreadPoolExecutor

import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem, hf_hub_download
from tokenizers import Tokenizer

from ragsearch.reports import COMPANIES, FOLDER

DATASET = "datasets/alea-institute/kl3m-data-edgar-10-k"
REVISION = "db0a4540aaf4b7409bb07f704d3e17d55bf4db90"
TOKENIZER = "alea-institute/kl3m-004-128k-cased"
FINGERPRINTS = {
    "Accenture": "088fe8cbc5826d6a92c2cf849f89e8c3ba739e40dc55b743a8bc47c4d9965668",
    "Cognizant": "77b7664088bc332bc2938b44e3035a658b571925751e83dd85ce3b3d148c0c04",
    "DXC": "bda628a6bcd95b12e3fdb96d878b7bdfb15d79d5538631938ab868369237ff9e",
    "Infosys": "cb0d07461fca601eda0e1937d8e81bbee994ae08b415cc552fe8c0fa359a1047",
    "Wipro": "3ba73e1a9f3b71f629e0dd6299f95938f019ce04b55c777b769f12c24d73fbe2",
}


def fingerprint(name: str) -> str:
    path = FOLDER / f"{name}.txt"
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


def find(args) -> list[tuple[str, list[int]]]:
    """Look through one dataset file's filing dates and names, then read only what matches."""
    fs, path, wanted = args
    found = []
    with fs.open(path, block_size=2**20) as file:
        table = pq.ParquetFile(file)
        for group in range(table.num_row_groups):
            names = table.read_row_group(group, ["filename"])["filename"].to_pylist()
            for row, filename in enumerate(names):
                if filename in wanted:
                    tokens = table.read_row_group(group, ["tokens"])["tokens"][row].as_py()
                    found.append((wanted[filename], tokens))
    return found


def main() -> None:
    wanted = {c.link.rsplit("/", 1)[1]: n for n, c in COMPANIES.items()
              if fingerprint(n) != FINGERPRINTS[n]}  # fmt: skip
    if wanted:
        fs = HfFileSystem(revision=REVISION)
        files = sorted(fs.glob(f"{DATASET}@{REVISION}/data/*.parquet"))
        tokenizer = Tokenizer.from_file(hf_hub_download(TOKENIZER, "tokenizer.json"))
        FOLDER.mkdir(exist_ok=True)
        with ThreadPoolExecutor(8) as pool:
            for found in pool.map(find, [(fs, f, wanted) for f in files]):
                for name, tokens in found:
                    (FOLDER / f"{name}.txt").write_text(tokenizer.decode(tokens))
    for name in COMPANIES:
        same = fingerprint(name) == FINGERPRINTS[name]
        print(f"{name}: {'ready' if same else 'MISSING OR DIFFERENT from the copy used'}")


if __name__ == "__main__":
    main()
