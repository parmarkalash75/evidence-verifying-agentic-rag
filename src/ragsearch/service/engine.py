"""Builds the agent the service runs, over every report page.

It is `agent3`, the version from the final test, plus the sign fix in signs.py. That makes it a
newer version, `agent3.1`, which has not been through the final test itself. No page is taken out
of the search.
"""

from dataclasses import dataclass

import pandas as pd
from qdrant_client import QdrantClient

from .. import store
from ..agent import Model, SelfCheckingAgent, plain
from ..budget import Budget
from ..data import load_pages
from ..passages import label_for
from ..searcher import Searcher
from . import forms
from .settings import Settings
from .signs import SignCheckedAgent, caution

VERSION = "agent3.1"
TESTED_VERSION = "agent3"  # the only one the final test's results describe
COLLECTION = "service_labelled"
SECOND_CHECKER = "gpt-6.2-sol"


def page_texts(pages: pd.DataFrame) -> dict[str, str]:
    return {p.context_id: f"{label_for(p.company_name, p.report_year)}\n{p.context}"
            for p in pages.itertuples()}  # fmt: skip


def connect(model: Model, key: str) -> Model:
    """Transport only: the real key, and shorter waits because a person is waiting."""
    client = model.chat.root_client
    client.timeout, client.max_retries = 90, 2
    if key:
        client.api_key = key
    return model


@dataclass
class Engine:
    agent: SelfCheckingAgent
    texts: dict[str, str]
    sources: dict[str, forms.Source]
    qdrant: QdrantClient

    def healthy(self) -> bool:
        try:
            return self.qdrant.collection_exists(COLLECTION)
        except Exception:  # noqa: BLE001  (any failure to answer means it is not healthy)
            return False

    def companies(self) -> list[forms.Company]:
        years: dict[str, set[int]] = {}
        for s in self.sources.values():
            years.setdefault(s.company, set()).add(s.report_year)
        return [forms.Company(company=c, report_years=sorted(years[c])) for c in sorted(years)]

    def reply(self, question: str, out: dict, request_id: str, trace_id: str | None) -> forms.Reply:
        """Turn the agent's record into the public answer."""
        released = not out["handed_over_because"]
        figures, steps, search = [], [], 0
        draft = next(t["form"] for t in reversed(out["tries"]) if t["step"] == "draft")
        if released:
            for f in draft["figures"]:
                page = out["pages"][f["page"] - 1]
                quote = plain(f["quote"])
                figures.append(forms.CitedFigure(
                    name=f["name"], meaning=f["meaning"], value=f["value"], quote=f["quote"],
                    quote_on_page=bool(quote) and quote in plain(self.texts[page]),
                    source=self.sources[page],
                ))  # fmt: skip
        values = {f["name"]: f["value"] for f in draft["figures"]} if released else {}
        note = caution(draft["formula"], draft["unit"], values) if released else None
        for t in out["tries"]:
            search += t["step"] == "draft"
            steps.append(forms.Step(search=search, step=t["step"], problem=t["problem"]))
        return forms.Reply(
            request_id=request_id, version=VERSION, status="answered" if released else "needs_person",
            question=question, answer=out["answer"] if released else None,
            reason=out["handed_over_because"] or None,
            caution=note, formula=draft["formula"] if released else None, figures=figures,
            pages_read=[self.sources[p] for p in out["pages"]], steps=steps,
            searches=out["searches"], cost_usd=round(out["usd"], 6),
            seconds=round(out["seconds"], 2), trace_id=trace_id,
        )  # fmt: skip


def build(settings: Settings) -> Engine:
    pages = load_pages()
    store.URL = settings.qdrant_url  # where the tested search code looks for Qdrant
    search = Searcher(COLLECTION, pages, set())
    texts = page_texts(pages)
    budget = Budget(settings.ledger, settings.budget_limit)
    writer, checker = (connect(Model(budget), settings.openai_key) for _ in range(2))
    second = connect(Model(budget, model=SECOND_CHECKER), settings.openai_key)
    agent = SignCheckedAgent(
        search, texts.__getitem__, writer, checker, f"service {VERSION}", second=second
    )
    sources = {
        p.context_id: forms.Source(
            page_id=p.context_id, company=p.company_name, report_year=int(p.report_year)
        )
        for p in pages.itertuples()
    }
    return Engine(agent, texts, sources, search.store.client)
