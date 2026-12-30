# Evidence-Verifying Agentic RAG: when should an AI say "I don't know"?

## The problem

Ask an AI assistant for a number from a 200-page annual report and it will usually give one, with the same confidence whether it read the right page or last year's. In finance, risk or consulting, a confident wrong number can cost more than no number.

So the useful question is not only "how accurate is it?" but "which answers can be used, and which should a person check?"

## What was built

A system that treats its first answer as a draft. It must name a page and a quote for every figure. Plain code confirms the figure is printed there and does the sum. Two AI models then check the company, the year and the item. If something is wrong it searches again, twice at most. After that it passes the question to a person and says why.

## How it was tested

Five versions answered the same 981 questions, from basic RAG up to the self-checking agent. For one question in five, the page with the answer was taken out, so the right response was "I don't know". The rules, targets and scoring code were fixed before the test, and it was run once.

## What came out

| | Basic RAG | Best simple version (two-way search) | Self-checking agent |
| --- | --- | --- | --- |
| Wrong answers, of 981 | 60 | 55 | **34** |
| Answerable questions answered | 67% | 95% | 94% |
| Cost per question | $0.0005 | $0.0004 | $0.0101 |

That is 43% fewer wrong answers than basic RAG (95% range: 18% to 63% fewer). The target was 30%, so it was met by the measured number, though the true gain could be smaller.

**Better search and self-checking did different jobs.** Better search let the system answer many more questions but hardly changed the number of wrong ones. Self-checking is what cut those.

## What did not work

- **The first self-checking version.** It met its targets on practice questions and then did no better than plain two-way search on fresh ones. The checker was the same model as the writer, so it agreed with the writer's mistakes. A stronger second model was added and tested on new questions. Even so, its own part of the gain (38 wrong answers down to 34) is not proven.
- **Reranking,** a common extra search step, did not help.
- **Spotting the bad answers.** A risk score caught 44% of the wrong answers (28% to 61%) by checking 19% of them. That is better than chance and not good enough to call any answer safe.

## The advice to a company

Run it as a supervised pilot, with a person checking every answer. Do not let it answer alone: 1 in 22 of its answers was wrong, and in 27 of those 34 cases no check objected.

Under stated assumptions ($100 per wrong answer, $50 an hour, 3 minutes to check, 12 minutes to find by hand), the agent with every answer checked costs $5.39 a question, against $12.00 with no AI. Checking only the risky answers pays off only when errors are cheap or checks are slow: 7 of 23 scenarios. These costs are assumed, not measured.

The full product document, with metrics and stop rules, is the [PRD](PRD.md).

## Limits

- One dataset, and questions that usually name the company and year. Real ones will be vaguer.
- Only AI has reviewed the final answer keys, so some "wrong" marks may be faulty.
- One run per version. No users were involved.
- After the test, a bug was found: from a loss to a profit, the percentage change could get the wrong sign. The service has the fix; the result above is for the version before it.

More: [live demo](https://evidence-verifying-agentic-rag.streamlit.app/), [final test](FINAL_TEST.md), [errors, risk and cost](../analysis/ANALYSIS.md), [decisions, failures and fixes](DECISIONS.md).
