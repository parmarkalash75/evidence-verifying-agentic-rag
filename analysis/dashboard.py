"""Dashboard: which AI answers can be trusted, which should a person check, and what does it cost?

Run: streamlit run dashboard.py      Free: it reads saved results and calls no AI.
"""

import sqlite3
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from build_database import DATABASE, ROOT, build, read_jsonl
from cost_model import Assumptions, break_even, compare, policies
from look import (
    CSS,
    INK,
    LINE,
    MUTED,
    OTHER,
    RIGHT,
    TIME,
    WRONG,
    answer_card,
    hero,
    progress,
    reveal_card,  # fmt: skip
    timeline,
    wall,
)
from risk_score import MODEL_FILE, RESULTS
from run_sql import queries

NAMES = {"basic": "Basic RAG", "labels": "Plus labels", "two_way": "Plus two-way search",
         "rerank": "Plus reranking", "agent3": "Self-checking agent"}  # fmt: skip
SHORT = {"basic": "Basic", "labels": "+ Labels", "two_way": "+ Two-way search",
         "rerank": "+ Reranking", "agent3": "Self-checking"}  # fmt: skip
SCORES = {"agent3": "Self-checking agent", "two_way": "Plus two-way search"}

st.set_page_config(page_title="Which AI answers can be trusted?", layout="wide")


@st.cache_resource(show_spinner="Waking up: loading 4,905 saved answers")
def prepare() -> None:
    """Build the database once. Visitors who arrive meanwhile wait, and never see half of it."""
    if not DATABASE.exists():
        unfinished = DATABASE.with_suffix(".part")
        build(with_final=True, path=unfinished)
        unfinished.replace(DATABASE)
    st.cache_data.clear()  # nothing read before this moment is reused


prepare()


@st.cache_data
def ask(name: str) -> pd.DataFrame:
    with sqlite3.connect(DATABASE) as db:
        return pd.read_sql(queries()[name], db)


@st.cache_resource
def plans() -> dict:
    """Every way of working whose cost is compared, with the answers each one uses."""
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


@st.cache_data
def every_square(version: str) -> list[tuple[str, str]]:
    """What one version did with each of the 981 questions, always in the same order."""
    with sqlite3.connect(DATABASE) as db:
        t = pd.read_sql("SELECT id, company, released, wrong FROM decisions JOIN questions "
                        "USING (set_name, id) WHERE set_name = 'final' AND version = ? "
                        "ORDER BY id", db, params=[version])  # fmt: skip
    if len(t) != 981:  # an error is not cached, so the next visit tries again
        raise RuntimeError(f"{len(t)} of 981 saved answers were loaded")
    kinds = ["p" if not r.released else "w" if r.wrong else "r" for r in t.itertuples()]
    words = {"p": "passed to a person", "w": "wrong", "r": "right"}
    return [(k, f"{c}: {words[k]}") for k, c in zip(kinds, t.company)]


# Six real final-test questions for the "Trust it or check it" game, chosen by hand for contrast:
# three that basic RAG got wrong and three it got right, one of which the agent got wrong.
GAME = ["finqa_test_196", "finqa_test_1120", "finqa_test_289",
        "finqa_test_391", "finqa_test_1", "finqa_test_201"]  # fmt: skip


@st.cache_data
def game_rounds() -> list[dict]:
    questions = pd.read_csv(ROOT / "questions/final.csv").set_index("id")
    verdicts = pd.read_csv(ROOT / "results/final_test_verdicts.csv").set_index(["version", "id"])
    replies = {v: {r["id"]: r for r in read_jsonl(ROOT / f"results/answers/final_{v}.jsonl")}
               for v in ("basic", "agent3")}  # fmt: skip
    rounds = []
    for i in GAME:
        q, basic, agent = questions.loc[i], replies["basic"][i], replies["agent3"][i]
        rounds.append({
            "question": q.question, "answer": basic["answer"], "working": basic["working"],
            "right": verdicts.loc[("basic", i), "result"] == "right",
            "key": key_says(q), "used": reports()[basic["cited"][0]],
            "needed": reports()[q.answer_page], "findable": bool(q.answerable),
            "agent": agent["answer"], "agent_result": verdicts.loc[("agent3", i), "result"],
        })  # fmt: skip
    return rounds


def show(chart: alt.Chart, height: int) -> None:
    st.altair_chart(
        chart.properties(height=height)
        .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=LINE, domain=False,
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
    return base.mark_bar(size=20, cornerRadiusEnd=4, color=WRONG) + base.mark_text(
        align="left", dx=5, color=INK
    ).encode(text=f"{text or value}:N")


st.html(CSS)
left, right = st.columns([1, 1.12], gap="large", vertical_alignment="center")
with left:
    st.html(hero(
        "Which AI answers can be trusted?",
        "An AI can read the wrong company’s report and still sound certain. This agent checks its "
        "own evidence and passes weak answers to a person. Every square is one of 981 real test "
        "questions about company annual reports.",
        [("43%", "fewer wrong answers than basic RAG: 34 against 60. 95% range: 18% to 63%"),
         ("93.8%", "of answerable questions answered. Basic RAG: 66.9%"),
         ("1 cent", "of AI per question. Basic RAG: 0.05 cents")],
    ))  # fmt: skip
with right:
    picked = st.segmented_control("Version of the system", list(NAMES), default="agent3",
                                  format_func=SHORT.get, key="wall")  # fmt: skip
    st.html(wall(every_square(picked or "agent3")))
    st.caption("Switch versions: each square keeps its place, so you can see which answers change.")

game, answers, result, errors, risk, cost = st.tabs(
    ["Trust it or check it?", "Watch the agent work", "The result", "Where it goes wrong",
     "Which answers to check", "What it costs"]
)  # fmt: skip


def guess(trusted: bool) -> None:
    st.session_state.guesses.append(trusted)
    st.session_state.shown = True


def onward() -> None:
    st.session_state.shown = False


def restart() -> None:
    st.session_state.update(guesses=[], shown=False)


@st.fragment
def play() -> None:
    rounds = game_rounds()
    st.session_state.setdefault("guesses", [])
    st.session_state.setdefault("shown", False)
    guesses, shown = st.session_state.guesses, st.session_state.shown
    hits = [g == r["right"] for g, r in zip(guesses, rounds)]
    st.subheader("Six real answers from a basic AI. Would you use them?")
    if len(guesses) == len(rounds) and not shown:
        used = sum(g and not r["right"] for g, r in zip(guesses, rounds))
        st.html(progress(hits, len(rounds)))
        st.html(reveal_card(
            f"You called {sum(hits)} of {len(rounds)} correctly", sum(hits) >= 4,
            [("Wrong answers you would have used", f"{used} of 3"),
             ("What the self-checking agent did with these six",
              "4 right, 1 passed to a person, 1 wrong"),
             ("Why it is hard", ("Wrong answers read just like right ones. In the full test the agent’s most "
              "common mistake was the right company in the wrong year, and it still made 34 "
              "mistakes in 981 questions.")),
             ("How these six were chosen", ("By hand, for contrast. Mistakes are more common here "
              "than in the full test, where basic RAG got 60 of its 552 answers wrong."))],
        ))  # fmt: skip
        st.button("Play again", on_click=restart, key="again")
        return
    n = len(guesses) - shown
    r = rounds[n]
    st.html(progress(hits, len(rounds)))
    a, b = st.columns([1.15, 1], gap="large")
    with a:
        st.html(answer_card(r["question"], r["answer"], r["working"]))
    with b:
        if not shown:
            st.markdown(f"**Round {n + 1} of {len(rounds)}.** The AI gives a figure and shows its "
                        "working. You can't see which report it read.")  # fmt: skip
            st.button("Trust it", on_click=guess, args=[True], key="trust", type="primary",
                      width="stretch", icon=":material/check:")  # fmt: skip
            st.button("Check it first", on_click=guess, args=[False], key="check",
                      width="stretch", icon=":material/search:")  # fmt: skip
            return
        verdict = "The answer was right" if r["right"] else "The answer was wrong"
        call = "Good call." if hits[n] else "It fooled you." if guesses[n] else "Too careful."
        facts = [("The AI read", r["used"])]
        if not r["right"]:
            facts += [("It needed", r["needed"] + ("" if r["findable"] else
                       ". That page was taken out of the search on purpose")),
                      ("Correct answer", r["key"])]  # fmt: skip
        facts.append(("The self-checking agent", {
            "right": f"Got it right: {r['agent']}", "wrong": f"Got it wrong: {r['agent']}",
            "refused": "Passed it to a person instead of guessing"}[r["agent_result"]]))  # fmt: skip
        st.html(reveal_card(f"{call} {verdict}.", hits[n], facts))
        last = n + 1 == len(rounds)
        st.button("See your score" if last else "Next answer", on_click=onward, key="next",
                  type="primary", width="stretch")  # fmt: skip


with game:
    play()

with result:
    st.subheader("The self-checking agent made the fewest mistakes of five versions")
    t = pd.read_csv(RESULTS.parent.parent / "results/final_test.csv")
    parts = t["wrong answers"].str.extract(r"([\d.]+)% \(([\d.]+) to ([\d.]+)\), (\d+)/")
    t = pd.DataFrame({"version": t.version.map(NAMES), "wrong answers, %": parts[0].astype(float),
                      "low": parts[1].astype(float), "high": parts[2].astype(float),
                      "wrong": parts[3].astype(int), "coverage": t.coverage.str.split(",").str[0],
                      "correct refusals": t["correct refusals"].str.split(",").str[0]})  # fmt: skip
    colour = alt.condition(alt.datum.version == NAMES["agent3"], alt.value(RIGHT), alt.value(OTHER))
    base = alt.Chart(t).encode(y=alt.Y("version:N", sort=None, title=None), tooltip=list(t.columns))
    show(
        base.mark_rule(strokeWidth=6, opacity=0.35, strokeCap="round").encode(
            x=alt.X("low:Q", title="wrong answers, % of 981 questions, with 95% range",
                    scale=alt.Scale(domain=[0, 8]), axis=alt.Axis(tickCount=8)), x2="high:Q",
            color=colour)
        + base.mark_circle(size=190, opacity=1).encode(x="wrong answers, %:Q", color=colour)
        + base.mark_text(dy=-17, color=INK, fontSize=13, fontWeight="bold").encode(
            x="wrong answers, %:Q", text=alt.Text("wrong answers, %:Q", format=".1f")),
        330,
    )  # fmt: skip
    st.caption("The questions and scoring rules were locked before the test, which was run once. "
               "The ranges overlap; tested on the same questions, the cut against basic RAG is 18% "
               "to 63%. Only AI has reviewed the answer keys. Data: T²-RAGBench (FinQA part), "
               "CC BY 4.0.")  # fmt: skip
    with st.expander("See the numbers"):
        st.dataframe(t.drop(columns=["low", "high"]), hide_index=True)

STEPS = {"draft": "Writes an answer from the pages it found",
         "figures": "Checks that every figure is printed on the page",
         "evidence": "Asks a checker whether the evidence fits the question",
         "again": "Asks a stronger model to check again"}  # fmt: skip


def story(r) -> list[tuple[str, str, str]]:
    """Each step the agent took, with what it found, as the timeline shows it."""
    steps, searched = [], ""
    for t in r.tries:
        if t["step"] == "draft":
            found = dict.fromkeys(reports()[p] for p in t["pages"])
            title = "Searches the reports again" if steps else "Searches 2,789 report pages"
            lead = f"Looking for: {escape(searched)}" if searched else ""
            steps.append(("ok", title, lead + f'<span class="src">Found: {escape(", ".join(found))}'
                          "</span>"))  # fmt: skip
        form = t["form"] or {}
        searched = form.get("search") or ""
        if t["problem"]:
            detail = "Stopped here. " + escape(t["problem"][:1].upper() + t["problem"][1:])
        elif t["step"] == "draft":
            detail = f"Draft answer: {escape(t['answer'])}"
        else:
            detail = "No problem found"
        steps.append(("stop" if t["problem"] else "ok", STEPS[t["step"]], detail))
    if r.released:
        steps.append(("ok" if not r.wrong else "stop", "Gives its answer", escape(r.answer)))
    else:
        steps.append(
            ("hand", "Passes the question to a person", "No answer is better than a guess")
        )
    return steps


with answers:
    st.subheader("Pick a question and watch the agent search, check and decide")
    st.caption("These are saved runs from the final test, replayed. No AI runs here.")
    every = saved_answers()
    KINDS = {
        "Right": every.result == "right",
        "Wrong": every.wrong == 1,
        "Passed to a person": every.released == 0,
    }
    a, b = st.columns([1, 1])
    kind = a.radio("Show answers that were", list(KINDS), horizontal=True, key="kind",
                   format_func=lambda k: f"{k} ({int(KINDS[k].sum())})")  # fmt: skip
    chosen = every[KINDS[kind]]
    company = b.selectbox("Company", ["All", *sorted(chosen.company.unique())], key="company")
    if company != "All":
        chosen = chosen[chosen.company == company]
    # Opens on a question where the agent caught its own mistake and tried again.
    first = list(chosen.id).index("finqa_test_497") if "finqa_test_497" in set(chosen.id) else 0
    picked = st.selectbox("Question", list(chosen.question), index=first, key="question")
    r = chosen.set_index("question").loc[picked]
    draft = next(t for t in reversed(r.tries) if t["step"] == "draft")
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        st.markdown("#### What it did")
        st.html(timeline(story(r)))
        st.caption(f"{r.seconds:.0f} seconds · ${r.usd:.4f} · {r.searches} search(es)")
    with right:
        st.markdown("#### What came out")
        if r.released:
            facts = [("Answer key", key_says(r))]
            for f in draft["form"]["figures"]:
                page = (reports()[draft["pages"][f["page"] - 1]]
                        if 1 <= f["page"] <= len(draft["pages"]) else "")  # fmt: skip
                facts.append((f"{f['name']} = {f['value']:,.12g}, {f['meaning']}",
                              f"“{f['quote']}” ({page})"))  # fmt: skip
            facts.append(("Sum, worked out in code", draft["form"]["formula"]))
            st.html(reveal_card(f"{r.answer} is {'wrong' if r.wrong else 'right'}", not r.wrong,
                                facts))  # fmt: skip
        else:
            st.html(reveal_card("Passed to a person", True, [
                ("Reason", r.handed_over_because),
                ("Was that the right call?", "It could have been answered: the page was there."
                 if r.answerable else "Yes. The page with the answer had been taken out."),
            ]))  # fmt: skip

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
    with st.expander("See the numbers"):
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
                                                    range=[RIGHT, OTHER]))  # fmt: skip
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
        chance.mark_line(color=MUTED, strokeDash=[4, 4], strokeWidth=1.5).encode(x=x, y=y)
        + alt.Chart(pd.concat(lines)).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=30))
        .encode(x=x, y=y, color=colour, tooltip=tips)
        + alt.Chart(pd.DataFrame(points)).mark_circle(size=180, opacity=1, stroke=INK,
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
    with st.expander("See the numbers"):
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
    stack = alt.Chart(long).mark_bar(size=18, stroke="#111110", strokeWidth=2).encode(
        y=alt.Y("policy:N", sort=order, title=None),
        x=alt.X("dollars:Q", title="dollars per question (assumed prices)", axis=alt.Axis(tickCount=8, format="$.0f")),
        color=alt.Color("cost:N", scale=alt.Scale(domain=parts, range=[WRONG, TIME, OTHER, RIGHT])),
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
    with st.expander("See the numbers"):
        st.dataframe(r.round(4), hide_index=True)
        st.markdown("**The 23 scenarios fixed beforehand** (self-checking agent, $ per question)")
        s = pd.read_csv(RESULTS / "cost_final_scenarios.csv")
        s.columns = [k.replace("agent3: ", "") for k in s.columns]
        st.dataframe(s[["scenario", "error cost", "check minutes", "break-even risk", "share checked",
                        "check nothing", "check risky answers", "check every answer", "no AI"]],
                     hide_index=True)  # fmt: skip
