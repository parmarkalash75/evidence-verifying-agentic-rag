"""A simple page for asking the service questions. It only talks to the service's web address.

Run it with:  API_URL=http://127.0.0.1:8000 DEMO_API_KEY=... streamlit run demo/app.py
The key stays on the server side of this page; a visitor's browser never receives it.
"""

import os

import httpx
import streamlit as st

API = os.environ.get("API_URL", "http://127.0.0.1:8000")
HEADERS = {"X-API-Key": os.environ.get("DEMO_API_KEY", "")}
STEPS = {
    "draft": "Write a draft",
    "figures": "Are the figures printed on the page?",
    "evidence": "Does the evidence fit the question?",
    "again": "Second check by a stronger model",
}


def call(method: str, path: str, **kwargs):
    """Returns (data, None), or (None, what to tell the visitor)."""
    try:
        r = httpx.request(method, API + path, headers=HEADERS, timeout=300, **kwargs)
        data = r.json()
    except (httpx.HTTPError, ValueError):
        return None, "The answering service could not be reached."
    if r.is_success:
        return data, None
    detail = data.get("detail", "Something went wrong.")
    if isinstance(detail, list):
        detail = "The question " + "; ".join(
            d["problem"].removeprefix("Value error, ") for d in detail
        )
    wait = r.headers.get("Retry-After")
    return None, f"{detail} Try again in {wait} seconds." if wait else detail


@st.cache_data(ttl=3600)
def companies():
    data, problem = call("GET", "/v1/companies")
    if problem:
        raise RuntimeError(problem)  # so that a failure is not remembered
    return {c["company"]: c["report_years"] for c in data}


@st.cache_data(ttl=3600)
def page_text(page_id: str) -> str:
    data, problem = call("GET", f"/v1/pages/{page_id}")
    if problem:
        raise RuntimeError(problem)
    return data["text"]


def named(source: dict) -> str:
    return f"{source['company']}, annual report {source['report_year']}"


def show(reply: dict) -> None:
    st.caption("Question")
    st.text(reply["question"])
    if reply["status"] == "answered":
        st.metric("Answer", reply["answer"])
        if reply["caution"]:
            st.info(reply["caution"])
        st.subheader("Where it comes from")
        for f in reply["figures"]:
            with st.container(border=True):
                st.text(f"{f['name']} = {f['value']:,g}   {f['meaning']}")
                st.text(f"“{f['quote']}”")
                note = "" if f["quote_on_page"] else " · quote is not word for word"
                st.caption(f"{named(f['source'])}{note}")
        st.text(f"Formula: {reply['formula']}")
        sources = {f["source"]["page_id"]: f["source"] for f in reply["figures"]}
    else:
        st.warning("Passed to a person. The evidence was too weak to give an answer.")
        st.text(f"Reason: {reply['reason']}")
        sources = {s["page_id"]: s for s in reply["pages_read"]}
    st.subheader("Check it yourself")
    for page_id, source in sources.items():
        with st.expander(named(source)):
            try:
                st.text(page_text(page_id))
            except RuntimeError as problem:
                st.error(str(problem))
    with st.expander("What the system did"):
        for s in reply["steps"]:
            st.text(f"Search {s['search']} · {STEPS[s['step']]} · {s['problem'] or 'fine'}")
    st.caption(f"{reply['seconds']:.0f} seconds · ${reply['cost_usd']:.4f} · "
               f"{reply['searches']} search(es) · version {reply['version']}")  # fmt: skip


st.set_page_config(page_title="Self-checking answers", page_icon=":mag:")
st.title("Ask a company annual report")
st.write(
    "Each answer shows its figures and pages. When the evidence is weak, the question goes to a "
    "person instead of getting a guess. Some answers will still be wrong: in the final test, 4.5% "
    "of the answers given were. That test was of agent3. This page runs agent3.1, a newer version "
    "with one fix, which has not been through the final test."
)
try:
    known = companies()
except RuntimeError as problem:
    st.error(str(problem))
    st.stop()
with st.expander(f"Companies and years you can ask about ({len(known)} companies)"):
    company = st.selectbox("Company", list(known), index=None, placeholder="Type a name")
    if company:
        st.write("Report years: " + ", ".join(map(str, known[company])))
with st.form("ask"):
    question = st.text_area(
        "Question", max_chars=500,
        placeholder="Name the company and the year. The answer is one number, or yes or no.",
    )  # fmt: skip
    asked = st.form_submit_button("Ask", type="primary")
st.caption("One question costs about 1 cent and takes about 10 seconds.")
if asked:
    st.session_state.pop("reply", None)
    with st.spinner("Searching, drafting and checking..."):
        reply, problem = call("POST", "/v1/answers", json={"question": question})
    if problem:
        st.error(problem)
    else:
        st.session_state.reply = reply
if "reply" in st.session_state:
    show(st.session_state.reply)
st.caption("Pages: T²-RAGBench (FinQA part), CC BY 4.0. AI was used to write the code.")
