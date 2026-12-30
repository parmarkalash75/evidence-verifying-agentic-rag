"""Turn the saved memos into two-page PDFs, and compare the companies on one page.

Usage: python scripts/render_memos.py [CHROME]     Writes results/memos/pdf/. Needs Chrome or Chromium.
"""

import html
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ragsearch import memo as m
from ragsearch.passages import label_for
from ragsearch.reports import COMPANIES, load_report, place

OUT = Path("results/memos/pdf")
MEASURES = {
    "growth_now": "Revenue growth, latest year", "growth_before": "Revenue growth, year before",
    "revenue": "Revenue", "op_margin_now": "Operating margin, latest year",
    "op_margin_before": "Operating margin, year before", "net_margin": "Net profit margin",
    "cash_margin": "Operating cash flow / revenue", "debt": "Total debt, leases left out",
    "debt_to_equity": "Debt / equity", "interest_cover": "Operating income / interest",
    "current_ratio": "Current assets / current liabilities",
    "america_share": "Revenue share, Americas or US", "top_ten": "Revenue share, ten largest clients",
    "attrition": "Voluntary staff attrition", "goodwill_share": "Goodwill / total assets",
}  # fmt: skip
CSS = """
@page{size:A4;margin:12mm 14mm 11mm}
*{box-sizing:border-box}body{font:8.7pt/1.36 'DejaVu Sans',Arial,sans-serif;font-stretch:condensed;color:#1c2430;margin:0}
h1{font-size:16pt;margin:0}h2{font-size:10pt;margin:8px 0 2px;color:#123b5d;border-bottom:1px solid #c9d3dc}
p{margin:2px 0 4px}.sub{color:#55616d;font-size:7.6pt}
.box{background:#eef3f7;border-left:4px solid #123b5d;padding:6px 9px;margin:7px 0}
.box b.big{font-size:11.5pt}
.rate{display:flex;gap:6px;margin:6px 0}.rate div{flex:1;border:1px solid #c9d3dc;padding:4px 6px;font-size:7.4pt}
.rate b{display:block;font-size:9pt}.strong{border-top:4px solid #2e7d4f!important}.watch{border-top:4px solid #c98a12!important}
.weak{border-top:4px solid #b3362b!important}.unknown{border-top:4px solid #7a8590!important}
table{border-collapse:collapse;width:100%;font-size:7.5pt}td,th{text-align:left;padding:2px 5px;border-bottom:1px solid #dde4ea;vertical-align:top}
th{background:#eef3f7}td.n{font-weight:bold;white-space:nowrap}.miss{color:#b3362b}
.q{color:#44505c;font-size:7.6pt;margin:0 0 4px 10px}ul{margin:2px 0;padding-left:16px}li{margin:1px 0}
.foot{font-size:6.9pt;color:#55616d;border-top:1px solid #c9d3dc;margin-top:7px;padding-top:4px}
.break{break-before:page}
"""


def e(x) -> str:
    return html.escape(str(x))


def reason(f: dict) -> str:
    """Why a person must look, short enough for the page."""
    why = f["why"]
    if why.startswith("not found"):
        return "The pages it found did not give this."
    if "is not printed" in why:
        return "The number is not printed on the page (a report may say “none” in words), so it was refused."
    if ":" in why and why.split(":")[0].split(",")[0] in (
        "company",
        "period",
        "item",
        "formula",
        "on_page",
    ):
        why = "The checker objected: " + why.split(":", 1)[1].strip()
    return why if len(why) <= 230 else why[:227].rsplit(" ", 1)[0] + "..."


def page_of(run, pages, f) -> str:
    found = dict.fromkeys(place(pages[f["pages"][x["page"] - 1]]) for x in f["figures"])
    return "; ".join(found)


def doc(title: str, body: str) -> str:
    return (f"<!DOCTYPE html><html lang=en><meta charset=utf-8><title>{e(title)}</title>"
            f"<style>{CSS}</style><body>{body}</body></html>")  # fmt: skip


def memo_html(name: str, run: dict) -> str:
    c, facts, words = COMPANIES[name], run["facts"], m.Memo(**run["writing"][-1]["words"])
    frame = load_report(name)
    pages = {row["context_id"]: row for _, row in frame.iterrows()}
    texts = {p.context_id: f"{label_for(p.company_name, p.report_year)}\n{p.context}"
             for p in frame.itertuples()}  # fmt: skip
    rows, look = [], []
    for k, f in facts.items():
        if f["value"] is None:
            rows.append(f"<tr><td>{MEASURES[k]}<td class='n miss'>to be confirmed<td>")
            look.append(f"<li><b>{MEASURES[k]}:</b> {e(reason(f))}")
            continue
        rows.append(
            f"<tr><td>{MEASURES[k]}<td class=n>{e(f['shown'])}<td>{e(page_of(run, pages, f))}"
        )
        if problem := m.trace(f, texts.get):
            look.append(f"<li><b>{MEASURES[k]}:</b> shown, but {e(problem)}.")
        for w in f["warnings"]:
            if "3 searches" in w:
                look.append(
                    f"<li><b>{MEASURES[k]}:</b> shown, but it took three searches to settle."
                )
    if other := m.other_revenue(facts["revenue"]["value"], "\n".join(texts.values())):
        look.insert(0, f"<li><b>Revenue and its growth:</b> {e(other)}")
    if len(run["risks"]) < 3:
        look.append(f"<li><b>Risks:</b> only {len(run['risks'])} passed the quote checks.")
    if run["writing"][-1]["problem"]:
        look.insert(0, "<li><b>Wording:</b> the last check still had an objection.")

    def say(t):
        return e(m.fill_in(t, facts))

    rating = "".join(
        f"<div class={level}>{a.capitalize()}<b>{level.capitalize()}</b>{e(why)}</div>"
        for a, (level, why) in run["card"].items()
    )
    risks = "".join(
        f"<p><b>{e(r['title'])}.</b> {e(r['statement'])}</p><p class=q>“{e(r['quote'])}” "
        f"({e(place(pages[r['page_id']]))})</p>" for r in run["risks"]
    )  # fmt: skip
    body = f"""<h1>{name}: company assessment</h1>
<p class=sub>Should a large company sign a five-year outsourcing contract with {name}? Based on one document:
its Form {c.form} for the year ended {c.year_end}, filed {c.filed}. Money in {c.currency}.</p>
<div class=box><b class=big>{e(run["advice"])}</b><p>{say(words.summary)}</p></div>
<div class=rate>{rating}</div>
<h2>Growth</h2><p>{say(words.growth)}</p><h2>Profitability</h2><p>{say(words.profitability)}</p>
<h2>Debt</h2><p>{say(words.debt)}</p><h2>Risk figures</h2><p>{say(words.risk)}</p>
<h2>Before signing</h2><ul>{"".join(f"<li>{say(x)}" for x in words.conditions)}</ul>
<div class=break></div>
<h2>Risks the report describes</h2>{risks}
<h2>For a person to check</h2><ul>{"".join(look) or "<li>Nothing was flagged."}</ul>
<h2>Every figure and where it stands in the report</h2>
<table><tr><th>Measure<th>Figure<th>Source</tr>{"".join(rows)}</table>
<div class=foot>Written by an AI system on 30 December 2026 from {name}'s own report. No person has checked it.
A demonstration, not investment advice. Figures were put in by a program after checking them against the page;
the words were written by an AI model. The rating follows written thresholds chosen for this project, not an industry standard.
“Page of the text” counts page breaks in the text copy; printed page numbers are used where they exist.
Original: {c.link}. Text copy: KL3M EDGAR 10-K dataset, ALEA Institute, CC BY 4.0.</div>"""
    return doc(f"{name}: company assessment", body)


def comparison_html(runs: dict) -> str:
    head = "".join(f"<th>{n}" for n in runs)
    rows = ["<tr><td><b>Recommendation</b>" + "".join(f"<td class=n style='white-space:normal'>{e(r['advice'])}" for r in runs.values())]  # fmt: skip
    for a in m.AREAS:
        rows.append(f"<tr><td>{a.capitalize()}" + "".join(
            f"<td>{r['card'][a][0].capitalize()}" for r in runs.values()))  # fmt: skip
    for k, label in MEASURES.items():
        rows.append(f"<tr><td>{label}" + "".join(
            f"<td class=n>{e(r['facts'][k]['shown'])}" if r["facts"][k]["value"] is not None
            else "<td class=miss>to be confirmed" for r in runs.values()))  # fmt: skip
    years = "; ".join(f"{n}: year to {COMPANIES[n].year_end}" for n in runs)
    body = f"""<h1>Five outsourcing suppliers compared</h1>
<p class=sub>The same 15 questions and the same rating rules for each company, from its own annual report.</p>
<table><tr><th>{head}</tr>{"".join(rows)}</table>
<div class=foot>{years}. The years end up to seven months apart. Accenture, Cognizant and DXC report under US rules,
Infosys and Wipro under international rules, and Wipro in rupees, so compare the percentages and ratios, not the money.
“To be confirmed” means the system could not find or prove the figure; the report may still hold it.
Written by an AI system on 30 December 2026. No person has checked it. A demonstration, not investment advice.</div>"""
    return doc("Five outsourcing suppliers compared", body)


def to_pdf(chrome: str, text: str, path: Path) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "memo.html"
        source.write_text(text)
        subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={tmp}/profile", f"--print-to-pdf={path.resolve()}",
                        source.as_uri()], check=True, capture_output=True, timeout=60)  # fmt: skip
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", path.read_bytes()))


def main():
    chrome = sys.argv[1] if len(sys.argv) > 1 else "google-chrome"
    OUT.mkdir(parents=True, exist_ok=True)
    runs, seconds = {}, {}
    for name in COMPANIES:
        start = time.time()
        runs[name] = json.loads(Path(f"results/memos/{name}.json").read_text())
        count = to_pdf(chrome, memo_html(name, runs[name]), OUT / f"{name}.pdf")
        seconds[name] = round(time.time() - start, 1)
        print(name, count, "pages", seconds[name], "seconds")
    print("Comparison", to_pdf(chrome, comparison_html(runs), OUT / "Comparison.pdf"), "page")
    Path("results/memos/pdf_seconds.json").write_text(json.dumps(seconds))


if __name__ == "__main__":
    main()
