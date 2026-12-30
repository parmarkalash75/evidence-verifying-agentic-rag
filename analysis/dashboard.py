"""Dashboard: which AI answers can be trusted, which should a person check, and what does it cost?

Run: streamlit run dashboard.py      Free: it reads saved results and calls no AI.
"""

import re
import sqlite3

import altair as alt
import pandas as pd
import streamlit as st

from build_database import DATABASE, ROOT, build, read_jsonl
from cost_model import Assumptions, break_even, compare, policies
from risk_score import MODEL_FILE, RESULTS
from run_sql import queries

BLUE, ORANGE, AQUA, YELLOW, INK, MUTED = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#191919", "#666666")  # fmt: skip
NAMES = {"basic": "Basic RAG", "labels": "Plus labels", "two_way": "Plus two-way search",
         "rerank": "Plus reranking", "agent3": "Self-checking agent"}  # fmt: skip
SCORES = {"agent3": "Self-checking agent", "two_way": "Plus two-way search"}

st.set_page_config(page_title="AI answer risk and cost", layout="wide")
if not DATABASE.exists():
    build(with_final=True)


@st.cache_data
def ask(name: str) -> pd.DataFrame:
    with sqlite3.connect(DATABASE) as db:
        return pd.read_sql(queries()[name], db)


@st.cache_resource
def plans() -> dict:
    return policies("final")


@st.cache_data
def saved_answers() -> pd.DataFrame:
    """The agent's answers to the final questions, with their verdicts and every step it took."""
    with sqlite3.connect(DATABASE) as db:
        t = pd.read_sql("SELECT * FROM decisions JOIN questions USING (set_name, id) "
                        "WHERE set_name = 'final' AND version = 'agent3'", db)  # fmt: skip
    steps = {r["id"]: r["tries"] for r in read_jsonl(ROOT / "results/answers/final_agent3.jsonl")}
    key = pd.read_csv(ROOT / "questions/final.csv")[["id", "value", "scale"]]
    return t.merge(key, on="id").assign(tries=t.id.map(steps)).sort_values("question")


def key_says(r) -> str:
    if r.kind == "yesno":
        return "yes" if r.value else "no"
    unit = {"percent": "%", "ratio": "x", "bps": " basis points"}.get(r.kind, "")
    size = {1e3: " thousand", 1e6: " million", 1e9: " billion"}.get(r.scale, "")
    return f"{r.value:,.4f}".rstrip("0").rstrip(".") + size + unit


@st.cache_data
def reports() -> dict[str, str]:
    t = pd.read_csv(ROOT / "analysis/pages.csv")
    return dict(zip(t.context_id, t.company_name + ", annual report " + t.report_year.astype(str)))


def plain(text: str) -> str:
    """So that dollar signs and stars in a report are shown as they are."""
    return re.sub(r"([\\`*_{}\[\]<>#$~|])", r"\\\1", str(text))


def show(chart: alt.Chart, height: int) -> None:
    st.altair_chart(
        chart.properties(height=height)
        .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor="#ececec", domain=False,
                        ticks=False, labelLimit=340)
        .configure_legend(labelColor=INK, title=None, orient="top", labelLimit=400)
        .configure_view(stroke=None),
        width="stretch",
    )  # fmt: skip


def bars(t: pd.DataFrame, value: str, label: str, title: str, text: str = "") -> alt.LayerChart:
    base = alt.Chart(t).encode(
        y=alt.Y(f"{label}:N", sort=None, title=None),
        x=alt.X(f"{value}:Q", title=title, axis=alt.Axis(tickMinStep=1, tickCount=8)),
        tooltip=list(t.columns),
    )
    return base.mark_bar(size=20, cornerRadiusEnd=4, color=BLUE) + base.mark_text(
        align="left", dx=5, color=INK
    ).encode(text=f"{text or value}:N")


st.title("Which AI answers can be trusted?")
st.caption(
    "981 locked questions on company annual reports, five versions of the system, 4,905 decisions. "
    "Results are measured. Costs of errors and of people's time are assumptions. "
    "Only AI has reviewed the answer keys. Data: T²-RAGBench (FinQA part), CC BY 4.0."
)
result, answers, errors, risk, cost = st.tabs(
    ["Result", "See the answers", "Where errors come from", "Risk score", "Cost"]
)

with result:
    st.subheader("The self-checking agent gave 43% fewer wrong answers than basic RAG")
    a, b, c = st.columns(3)
    a.metric("Wrong answers, agent against basic RAG", "34 against 60")
    a.caption("43% fewer. 95% range: 18% to 63% fewer.")
    b.metric("Answerable questions it answered", "93.8%")
    b.caption("95% range: 91.7% to 95.7%. Basic RAG: 66.9%.")
    c.metric("AI cost per question", "1.0 cent")
    c.caption("Basic RAG: 0.05 cents. Not compared with the OpenAI bill.")
    t = pd.read_csv(RESULTS.parent.parent / "results/final_test.csv")
    parts = t["wrong answers"].str.extract(r"([\d.]+)% \(([\d.]+) to ([\d.]+)\), (\d+)/")
    t = pd.DataFrame({"version": t.version.map(NAMES), "wrong answers, %": parts[0].astype(float),
                      "low": parts[1].astype(float), "high": parts[2].astype(float),
                      "wrong": parts[3].astype(int), "coverage": t.coverage.str.split(",").str[0],
                      "correct refusals": t["correct refusals"].str.split(",").str[0]})  # fmt: skip
    base = alt.Chart(t).encode(y=alt.Y("version:N", sort=None, title=None), tooltip=list(t.columns))
    show(
        base.mark_rule(color="#9dc8f7", strokeWidth=4).encode(
            x=alt.X("low:Q", title="wrong answers, % of 981 questions, with 95% range",
                    scale=alt.Scale(domain=[0, 8]), axis=alt.Axis(tickCount=8)), x2="high:Q")
        + base.mark_circle(size=120, color=BLUE, opacity=1).encode(x="wrong answers, %:Q")
        + base.mark_text(dy=-13, color=INK).encode(
            x="wrong answers, %:Q", text=alt.Text("wrong answers, %:Q", format=".1f")),
        260,
    )  # fmt: skip
    st.dataframe(t.drop(columns=["low", "high"]), hide_index=True)

with answers:
    st.subheader("What the self-checking agent did with each of the 981 questions")
    st.caption("Saved from the final test and replayed. Nothing is asked again and no AI runs here.")
    every = saved_answers()
    KINDS = {
        "Right": every.result == "right",
        "Wrong": every.wrong == 1,
        "Passed to a person": every.released == 0,
    }
    a, b = st.columns([1, 2])
    kind = a.radio("Show answers that were", list(KINDS), horizontal=True, key="kind",
                   format_func=lambda k: f"{k} ({int(KINDS[k].sum())})")  # fmt: skip
    chosen = every[KINDS[kind]]
    company = b.selectbox("Company", ["All", *sorted(chosen.company.unique())], key="company")
    if company != "All":
        chosen = chosen[chosen.company == company]
    picked = st.selectbox("Question", list(chosen.question), key="question")
    r = chosen.set_index("question").loc[picked]
    draft = next(t for t in reversed(r.tries) if t["step"] == "draft")
    if r.released:
        st.metric("Answer released", r.answer)
        st.markdown("Marked **right** by the answer key." if kind == "Right"
                    else f"Marked **wrong**. The answer key says {plain(key_says(r))}.")  # fmt: skip
        for f in draft["form"]["figures"]:
            with st.container(border=True):
                st.markdown(f"**{f['name']} = {f['value']:,.12g}** {plain(f['meaning'])}")
                st.markdown(f"“{plain(f['quote'])}”")
                if 1 <= f["page"] <= len(draft["pages"]):
                    st.caption(reports()[draft["pages"][f["page"] - 1]])
        st.text(f"Formula: {draft['form']['formula']}")
    else:
        st.warning("Passed to a person. The evidence was too weak to give an answer.")
        st.markdown(f"**Reason:** {plain(r.handed_over_because)}")
        st.markdown("The page with the answer was left in the search, so it could have been found."
                    if r.answerable else
                    "The page with the answer had been taken out, so this was the right response.")  # fmt: skip
    STEPS = {"draft": "Write a draft", "figures": "Are the figures printed on the page?",
             "evidence": "Does the evidence fit the question?",
             "again": "Second check by a stronger model"}  # fmt: skip
    st.markdown("**What it did, step by step**")
    for n, t in enumerate(r.tries, 1):
        note = f"**Problem:** {plain(t['problem'])}" if t["problem"] else "fine"
        st.markdown(f"{n}. {STEPS[t['step']]} · {note}")
    st.caption(f"{r.seconds:.0f} seconds · ${r.usd:.4f} · {r.searches} search(es)")

with errors:
    st.subheader("The agent's most common mistake: right company, wrong year")
    version = st.selectbox("Version", list(NAMES), index=4, format_func=NAMES.get, key="version")
    left, right = st.columns(2)
    with left:
        t = ask("04_which_page_did_wrong_answers_cite").query("version == @version")
        t = t.assign(source=t.source_of_the_wrong_answer.str[2:].str.capitalize())
        st.markdown("**Page used by the wrong answers**")
        show(bars(t[["source", "wrong", "pct_of_wrong"]], "wrong", "source", "wrong answers"), 230)
        st.caption("By the first page the answer cited, against the page the answer key names.")
    with right:
        t = ask("02_wrong_by_page_available").query("version == @version")
        t = t.assign(page=t.page.str.capitalize(), shown=t.wrong_pct.map("{:.1f}%".format))
        st.markdown("**Wrong answers when the right page is there, or missing**")
        show(bars(t[["page", "wrong_pct", "wrong", "questions", "shown"]], "wrong_pct", "page",
                  "wrong answers, % of questions", "shown"), 230)  # fmt: skip
    st.markdown("**Why the agent's checks miss mistakes**")
    st.write(
        "27 of its 34 wrong answers were wrong in the first draft and no check objected. "
        "23 of the 34 sit on questions that at least three other versions also got wrong."
    )
    st.dataframe(ask("08_what_each_check_objected_to"), hide_index=True)
    with st.expander("All SQL queries and their answers"):
        name = st.selectbox("Query", list(queries()))
        st.code(queries()[name], language="sql")
        st.dataframe(ask(name), hide_index=True)

with risk:
    st.subheader("Checking the riskiest fifth of answers catches about half of the mistakes")
    t = pd.read_csv(RESULTS / "risk_final.csv")
    for column, (v, label) in zip(st.columns(2), SCORES.items()):
        r = t[(t.version == v) & (t.rule == "risk score")].iloc[0]
        column.metric(f"{label}: wrong answers caught", r["wrong answers caught"].split(" ")[0])
        column.caption(f"{r.caught} of {r.wrong}, by checking {r.sent} of {r.answers} answers. "
                       f"95% range: {r['wrong answers caught'].split('(')[1][:-1]}%.")  # fmt: skip
    scored = pd.read_csv(RESULTS / "risk_final_answers.csv")
    lines, points = [], []
    models = pd.read_json(MODEL_FILE)
    for v, label in SCORES.items():
        s = scored[scored.version == v]
        # Equal scores are taken together, so the line joins the points a cutoff can really reach.
        steps = s.groupby("risk").wrong.agg(["size", "sum"])[::-1].cumsum()
        lines.append(pd.DataFrame({
            "version": label, "checked, %": [0, *(steps["size"] / len(s) * 100)],
            "caught, %": [0, *(steps["sum"] / s.wrong.sum() * 100)]}))  # fmt: skip
        flag = s.risk >= models["agent" if v == "agent3" else v]["cutoff"]
        points.append({"version": label, "checked, %": flag.mean() * 100,
                       "caught, %": s.wrong[flag].sum() / s.wrong.sum() * 100})  # fmt: skip
    colour = alt.Color("version:N", scale=alt.Scale(domain=list(SCORES.values()),
                                                    range=[BLUE, ORANGE]))  # fmt: skip
    x = alt.X(
        "checked, %:Q",
        title="answers sent to a person, %",
        scale=alt.Scale(domain=[0, 100]),
        axis=alt.Axis(tickCount=10),
    )
    y = alt.Y(
        "caught, %:Q",
        title="wrong answers caught, %",
        scale=alt.Scale(domain=[0, 100]),
        axis=alt.Axis(tickCount=10),
    )
    tips = [
        "version",
        alt.Tooltip("checked, %", format=".1f"),
        alt.Tooltip("caught, %", format=".1f"),
    ]
    chance = alt.Chart(pd.DataFrame({"checked, %": [0, 100], "caught, %": [0, 100]}))
    show(
        chance.mark_line(color="#9c9c9c", strokeDash=[4, 4], strokeWidth=1.5).encode(x=x, y=y)
        + alt.Chart(pd.concat(lines)).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=30))
        .encode(x=x, y=y, color=colour, tooltip=tips)
        + alt.Chart(pd.DataFrame(points)).mark_circle(size=180, opacity=1, stroke="white",
                                                      strokeWidth=2)
        .encode(x=x, y=y, color=colour, tooltip=tips),
        380,
    )  # fmt: skip
    st.caption("Large dots: the cutoffs fixed before the test. Dashed line: checking at random. "
               "The rest of the curve is for looking only; no cutoff was chosen from it.")  # fmt: skip
    st.warning(
        "The agent's score is weak below its cutoff: 14 of its 34 wrong answers were among the two "
        "fifths it called safest. A low score is not proof that an answer is right."
    )
    st.dataframe(t, hide_index=True)
    st.markdown("**Expected and actual wrong answers, by fifths of risk**")
    st.dataframe(pd.read_csv(RESULTS / "risk_final_bands.csv"), hide_index=True)

with cost:
    st.subheader("Change the assumptions and see which way of working costs least")
    st.caption("Every slider is an assumption, not a measurement. The starting values were fixed "
               "before the final answers were used.")  # fmt: skip
    a, b, c = st.columns(3)
    error = a.select_slider("Cost of using one wrong answer, $",
                            [10, 25, 50, 75, 100, 150, 250, 500, 1000, 2500], 100)  # fmt: skip
    hourly = a.slider("Analyst time, $ per hour", 10, 150, 50, 5)
    check = b.slider("Minutes to check one answer", 0.5, 10.0, 3.0, 0.5)
    find = b.slider("Minutes to find an answer by hand", 2, 60, 12)
    catches = c.slider("Wrong answers a person notices when checking, %", 50, 100, 90, 5)
    human = c.slider("Answers a person working alone gets wrong, %", 0, 10, 2)
    now = Assumptions(error, hourly, check, find, catches / 100, human / 100)
    r = compare(plans(), now)
    limit = break_even(now)
    r["policy"] = [
        ": ".join([NAMES.get(p.split(": ")[0], "No AI"), p.split(": ")[1]]) for p in r.policy
    ]
    best, none = r.iloc[0], r[r.policy.str.startswith("No AI")].iloc[0]
    a, b, c = st.columns(3)
    a.metric("Cheapest way of working", f"${best.total:.2f} a question")
    a.caption(best.policy)
    b.metric("A person answers everything", f"${none.total:.2f} a question")
    b.caption(f"The cheapest way costs {abs(1 - best.total / none.total):.0%} "
              f"{'less' if best.total < none.total else 'more'}.")  # fmt: skip
    c.metric("Check an answer if its risk is above", f"{limit:.1%}" if limit < 1 else "never")
    c.caption("The break-even point: cost of a check against the loss it avoids.")
    parts = ["errors released", "checking", "finding by hand", "AI"]
    long = r.melt(["policy", "total"], parts, "cost", "dollars").assign(
        order=lambda t: t.cost.map(parts.index)
    )
    order = list(r.policy)
    stack = alt.Chart(long).mark_bar(size=18, stroke="white", strokeWidth=2).encode(
        y=alt.Y("policy:N", sort=order, title=None),
        x=alt.X("dollars:Q", title="dollars per question (assumed prices)", axis=alt.Axis(tickCount=8, format="$.0f")),
        color=alt.Color("cost:N", scale=alt.Scale(domain=parts, range=[BLUE, ORANGE, AQUA, YELLOW])),
        order="order:Q",
        tooltip=["policy", "cost", alt.Tooltip("dollars", format="$.3f"),
                 alt.Tooltip("total", format="$.2f")],
    )  # fmt: skip
    totals = (
        alt.Chart(r)
        .mark_text(align="left", dx=5, color=INK)
        .encode(
            y=alt.Y("policy:N", sort=order), x="total:Q", text=alt.Text("total:Q", format="$.2f")
        )
    )
    show(stack + totals, 460)
    st.dataframe(r.round(4), hide_index=True)
    st.markdown("**The 23 scenarios fixed beforehand** (self-checking agent, $ per question)")
    s = pd.read_csv(RESULTS / "cost_final_scenarios.csv")
    s.columns = [k.replace("agent3: ", "") for k in s.columns]
    st.dataframe(s[["scenario", "error cost", "check minutes", "break-even risk", "share checked",
                    "check nothing", "check risky answers", "check every answer", "no AI"]],
                 hide_index=True)  # fmt: skip
