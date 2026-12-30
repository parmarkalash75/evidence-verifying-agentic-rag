"""Read each full annual report, answer the 15 fixed questions, and write the memo's words.

Usage: python scripts/run_memos.py [--rewrite] COMPANY...      (needs Qdrant; this costs money)
Saves results/memos/<company>.json. A finished company is not run again. --rewrite keeps the
saved answers to the 15 questions and only finds the risks and writes the words again.
"""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ragsearch import memo as m
from ragsearch.agent import Model, SelfCheckingAgent
from ragsearch.budget import Budget
from ragsearch.embed import embed_passages
from ragsearch.keywords import KeywordEncoder
from ragsearch.passages import label_for, make_passages
from ragsearch.reports import AREA, COMPANIES, load_report, questions_for
from ragsearch.searcher import Searcher
from ragsearch.store import PassageStore

OUT = Path("results/memos")
MOST = 3.50  # US dollars this script may add to the project's spending
SOL = "gpt-6.2-sol"


def index(name: str, pages) -> Searcher:
    passages = make_passages(pages, labelled=True)
    texts = [p.text for p in passages]
    collection = f"report_{name.lower()}"
    words = KeywordEncoder(texts)
    PassageStore(collection).build(passages, embed_passages(texts), {"words": words.passages()})
    return Searcher(collection, pages, set())


def find_risks(name, search, texts, luna, sol):
    """Three risks with quotes. Those whose quote fails either check are dropped, and said so."""
    ids = []
    for q in m.RISK_SEARCHES:
        ids += [p for p in search(q.format(co=name))[:2] if p not in ids]
    shown = "\n\n".join(f"=== Page {n} ===\n{texts[i]}" for n, i in enumerate(ids, 1))
    got, usd = luna.fill(m.Risks, m.RISKS, shown, f"memo {name} risks")
    kept, dropped = [], []
    for r in got.risks[:5] if got else []:
        why = m.risk_problem(r, [texts[i] for i in ids])
        entry = r.model_dump() | {"page_id": ids[r.page - 1] if 1 <= r.page <= len(ids) else ""}
        (dropped if why else kept).append(entry | {"why": why})
    if kept:
        listed = "\n\n".join(f'{n}. {r["title"]}: {r["statement"]}\nQuote: "{r["quote"]}"'
                             for n, r in enumerate(kept, 1))  # fmt: skip
        seen, more = sol.fill(m.RiskVerdicts, m.RISK_CHECK, listed, f"memo {name} risk check")
        usd += more
        bad = {v.number: v.problem for v in seen.verdicts if not v.supported} if seen else {}
        dropped += [r | {"why": bad[n]} for n, r in enumerate(kept, 1) if n in bad]
        kept = [r for n, r in enumerate(kept, 1) if n not in bad]
    return kept[:3], dropped, usd


def write_words(name, facts, card, advice, risks, sol):
    """Draft, check by plain code, check by a second call. Three tries at most."""
    lines = [f"Company: {name}", f"Recommendation: {advice}", "", "Rating:"]
    lines += [f"- {area}: {level} ({why})" for area, (level, why) in card.items()]
    lines += ["", "Checked figures:"]
    for k, f in facts.items():
        shown = f["shown"] if f["value"] is not None else "MISSING, could not be confirmed"
        note = f" [note: {f['note']}]" if k == "america_share" and f["value"] is not None else ""
        lines.append(f"- {{{k}}} ({AREA[k]}; {m.NAMES[k]}): {shown}{note}")
    lines += ["", "Risks found:"] + [f"- {r['title']}: {r['statement']}" for r in risks]
    given, usd, history, problem = "\n".join(lines), 0.0, [], ""
    for _ in range(3):
        prompt = given + (f"\n\nYour last try was not accepted: {problem}" if problem else "")
        words, spent = sol.fill(m.Memo, m.WRITE, prompt, f"memo {name} writing")
        usd += spent
        problem = m.wording_problem(words, facts) if words else "no usable memo"
        if not problem:
            text = "\n\n".join(m.fill_in(p, facts) for p in m.parts(words))
            verdict, spent = sol.fill(m.MemoVerdict, m.MEMO_CHECK,
                                      f"{given}\n\n=== Memo ===\n{text}", f"memo {name} memo check")  # fmt: skip
            usd += spent
            if verdict is None or verdict.verdict == "rewrite":
                problem = "; ".join(verdict.problems) if verdict else "no usable review"
        history.append({"words": words.model_dump() if words else None, "problem": problem})
        if not problem:
            break
    return history, usd


def run(name: str, budget: Budget, saved: dict | None = None) -> None:
    c, start = COMPANIES[name], time.time()
    pages = load_report(name)
    search = index(name, pages)
    texts = {p.context_id: f"{label_for(p.company_name, p.report_year)}\n{p.context}"
             for p in pages.itertuples()}  # fmt: skip
    indexed = time.time()
    luna, sol = Model(budget), Model(budget, SOL)
    agent = SelfCheckingAgent(
        search, texts.__getitem__, luna, luna, f"memo {name} agent3", second=sol
    )
    asked = questions_for(c)
    if saved:
        answers = saved["answers"]
    else:
        with ThreadPoolExecutor(15) as pool:
            answers = dict(zip(asked, pool.map(agent.run, asked.values())))
    answered = time.time()
    facts = {k: m.fact(k, r, c.currency) for k, r in answers.items()}
    card = m.scorecard({k: f["value"] for k, f in facts.items()})
    advice = m.recommend(card)
    risks, dropped, risk_usd = find_risks(name, search, texts, luna, sol)
    history, write_usd = write_words(name, facts, card, advice, risks, sol)
    done = time.time()
    seconds = {"indexing": indexed - start, "questions": answered - indexed}
    if saved:  # these two were timed when the questions were asked
        seconds = {k: saved["seconds"][k] for k in seconds}
    result = {
        "company": name, "questions": asked, "answers": answers, "facts": facts, "card": card,
        "advice": advice, "risks": risks, "risks_dropped": dropped, "writing": history,
        "pages": len(pages),
        "seconds": seconds | {"risks and writing": done - answered},
        "usd": {"questions": sum(r["usd"] for r in answers.values()), "risks": risk_usd,
                "writing": write_usd},
    }  # fmt: skip
    (OUT / f"{name}.json").write_text(json.dumps(result, indent=1))
    print(name, advice, {k: round(v) for k, v in result["seconds"].items()},
          f"${sum(result['usd'].values()):.3f}", "missing:",
          [k for k, f in facts.items() if f["value"] is None], flush=True)  # fmt: skip


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    money = Budget()
    money.limit = min(money.limit, money.spent + MOST)
    rewrite = "--rewrite" in sys.argv
    for company in [a for a in sys.argv[1:] if a != "--rewrite"]:
        path = OUT / f"{company}.json"
        if path.exists() and not rewrite:
            print(company, "already done")
        else:
            run(company, money, json.loads(path.read_text()) if rewrite else None)
