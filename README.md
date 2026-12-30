# Evidence-Verifying Agentic RAG

**An AI system that answers questions from company annual reports, checks its own evidence, and passes weak answers to a person instead of guessing.**

**[Open the live demo](https://evidence-verifying-agentic-rag.streamlit.app/)**: guess which real AI answers to trust, watch the agent check itself, and look through all 981 saved test answers, including the wrong ones. It replays saved answers and runs no AI. After a quiet spell it may need a click to wake up.

[![The live demo: a wall of 981 squares, one for each test question, showing 724 right, 34 wrong and 223 passed to a person](docs/images/demo.png)](https://evidence-verifying-agentic-rag.streamlit.app/)

A normal RAG system (one that searches documents and lets an AI answer from what it finds) can sound just as sure when it used the wrong page. The question behind this project: which AI answers can a company trust, and which should a person check?

"Verifying" is what it does, not a guarantee: 1 in 22 of its answers in the final test was still wrong. The documents call it the *self-checking agent*.

## Result

On 981 locked test questions, run once, the self-checking version gave **43% fewer wrong answers than basic RAG** (95% range: 18% to 63% fewer) and still answered **94% of the answerable questions** (92% to 96%).

![Wrong answers for five versions, with 95% ranges: basic RAG 6.1%, plus labels 5.7%, plus two-way search 5.6%, plus reranking 5.8%, self-checking agent 3.5%](docs/images/result.png)

| 981 questions | Basic RAG | Plus labels | Plus two-way search | Plus reranking | Self-checking |
| --- | --- | --- | --- | --- | --- |
| Wrong answers | 60 (6.1%) | 56 (5.7%) | 55 (5.6%) | 57 (5.8%) | **34 (3.5%)** |
| Answerable questions answered | 66.9% | 89.9% | 95.0% | 91.6% | 93.8% |
| Cost per question | $0.0005 | $0.0005 | $0.0004 | $0.0004 | $0.0101 |

**Read this with the result:**

- The target was 30% fewer. The range includes gains below that, so the true gain could be smaller.
- Against two-way search, the strongest simple version, the cut is 38% (21% to 55%).
- 1 in 22 of the answers it gave was still wrong. It is not fit to run without a person checking.
- Only AI has reviewed the final answer keys. No person has checked them.
- The result belongs to the tested version, `agent3`. The service in this repository runs `agent3.1`, which has one bug fix and has not been through the test.

All limits: [final test](docs/FINAL_TEST.md).

## How it works

```mermaid
flowchart LR
    Q[Question] --> S[Search by meaning<br/>and by exact words]
    S --> D[Draft: every figure<br/>with a page and a quote]
    D --> C[Plain code: is each figure<br/>on its page? Do the sum]
    C --> E[Two AI models check<br/>company, year, item, sum]
    E -->|fine| A[Answer with sources]
    E -->|problem| R{Searched<br/>3 times?}
    R -->|no| S
    R -->|yes| P[Pass to a person<br/>with the reason]
```

| Part | Tool |
| --- | --- |
| Agent steps | LangGraph, with LangChain connecting the models |
| Search | Qdrant (vector database), `snowflake-arctic-embed-xs`, BM25 word search |
| Models | GPT-6 Luna writes and checks, GPT-6.2 Sol checks again |
| Scoring | Our own exact-number checker, plain code with no AI |
| Service | FastAPI and Docker, with keys, rate limits and Langfuse tracing |
| Analysis | SQL (SQLite), scikit-learn, Streamlit |

## The proof

| What | Where |
| --- | --- |
| Live demo and dashboard | [evidence-verifying-agentic-rag.streamlit.app](https://evidence-verifying-agentic-rag.streamlit.app/) |
| The story in two minutes | [Case study](docs/CASE_STUDY.md) |
| Final test: all five versions, ranges, limits | [FINAL_TEST.md](docs/FINAL_TEST.md) |
| Every answer and verdict | [final_test_verdicts.csv](results/final_test_verdicts.csv), [saved answers](results/answers) |
| Rules written before the test | [FINAL_TEST_RULES.md](questions/FINAL_TEST_RULES.md) |
| How the agent was built, including the version that failed | [SELF_CHECK.md](docs/SELF_CHECK.md) |
| Errors, risk score and cost | [ANALYSIS.md](analysis/ANALYSIS.md), [SQL queries](analysis/queries.sql) |
| Product document with a go/no-go | [PRD.md](docs/PRD.md) |
| Two-page company assessments, made by the system | [MEMOS.md](docs/MEMOS.md), [PDFs](results/memos/pdf) |
| The service and its demo page | [SERVICE.md](docs/SERVICE.md) |
| Decisions, failures and fixes | [DECISIONS.md](docs/DECISIONS.md) |
| Earlier steps | [Search](docs/SEARCH.md), [question sets](docs/QUESTIONS.md), [model choice](docs/MODEL_CHOICE.md), [basic answers](docs/ANSWERS.md) |

## Check the results yourself

You need Python 3.12 or newer and [uv](https://docs.astral.sh/uv/). This is free, needs no account, and takes about a minute:

```
uv sync
uv run python scripts/reproduce.py
```

It scores the saved answers again, rebuilds every results table and compares each with the published one. It also checks that ten files locked before the final test have not changed.

It checks the scoring, not the AI. The final questions have been used, so asking the models again would be a new experiment.

**Look through the answers and the dashboard:**

```
cd analysis
uv sync
uv run streamlit run dashboard.py
```

![The dashboard replaying one saved answer: the answer, the figures with their quotes and pages, and each check](docs/images/answer.png)

**Run the tests.** Four of them need the search database and are skipped without it:

```
docker compose up -d
uv run pytest
```

**Repeat the search results** (free, about 15 minutes on 4 cores): `uv run python scripts/benchmark.py`. **Ask new questions** (about 1 cent each, needs an OpenAI key): see [SERVICE.md](docs/SERVICE.md).

## Where things are

| Folder | What is in it |
| --- | --- |
| `src/ragsearch/` | The system: search, agent, checker, memos and service |
| `scripts/` | One script for each step, from drawing questions to scoring |
| `questions/` | Question sets, every change made to them, and the rules |
| `results/` | Saved answers and results tables |
| `analysis/` | SQL, risk score, cost model and dashboard, with its own packages |
| `demo/` | A page for asking the running service questions |
| `tests/` | Automated tests |

## Credit

Questions and report pages: [T²-RAGBench](https://huggingface.co/datasets/G4KMU/t2-ragbench) (FinQA part), CC BY 4.0. Changes made to them and other sources: [DATA.md](DATA.md). Code: [MIT licence](LICENSE).

AI was used to write the code.
