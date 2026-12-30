"""Every link between files here must lead somewhere, in the exact spelling GitHub needs."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
PAGES = [p for p in ROOT.rglob("*.md") if not {".venv", "cache", ".pytest_cache"} & set(p.parts)]


@pytest.mark.parametrize("page", PAGES, ids=lambda p: str(p.relative_to(ROOT)))
def test_links_between_files(page):
    links = re.findall(r"\]\(([^)\s]+)\)", page.read_text())
    local = [k.split("#")[0] for k in links if not re.match(r"https?:|mailto:|#", k)]
    assert not [k for k in local if not (page.parent / k).exists()]


def test_nothing_private_is_tracked():
    done = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    names = done.stdout.split()
    assert not [n for n in names if n.startswith("reports/") or Path(n).name == ".env"]
