# PRD: Self-checking research assistant

30 December 2026

**Recommendation: go for a supervised pilot, where a person checks every answer. No-go for releasing answers unchecked.** The assistant gave 43% fewer wrong answers than basic RAG, but 1 in 22 of the answers it released was still wrong, and nothing built so far can say reliably which one.

Results marked "measured" come from 981 locked test questions. Costs are assumptions. No users were interviewed or tested.

## Problem

Analysts look up figures in long annual reports. An ordinary AI assistant can answer from the wrong page and sound just as sure as when it is right. The product question is which answers a company can use, and which a person should check first.

**Assumed user:** an analyst in finance, risk or consulting who needs one figure with its source. **Assumed need:** a fast answer, or an honest "I don't know", with the page to check it against. Both need confirming with real users before any wider launch.

## What it does

1. Searches the reports by meaning and by exact words, using company and year labels.
2. Drafts an answer. Each figure has a page and a quote, and a calculator does the sum.
3. Checks that every figure is printed on its page, then has two AI models check company, year, item and sum.
4. Decides: release the answer, search again (twice at most), or pass the question to a person with the reason.

**Not included:** advice, forecasts, questions needing several reports, and any action taken without a person.

## Versions compared

Measured on the same 981 questions. 785 had their answer page available and 196 had it removed, so the right response there was "I don't know".

| Version | Wrong answers | Answerable questions answered | Correct refusals | AI cost per 1,000 questions |
| --- | --- | --- | --- | --- |
| Basic RAG | 60 (6.1%) | 66.9% | 86.2% | $0.49 |
| Plus labels | 56 (5.7%) | 89.9% | 83.2% | $0.49 |
| Plus two-way search | 55 (5.6%) | 95.0% | 81.1% | $0.37 |
| Plus reranking | 57 (5.8%) | 91.6% | 82.7% | $0.41 |
| **Self-checking agent** | **34 (3.5%)** | **93.8%** | **88.8%** | **$10.05** |

The 95% range for the 43% cut is 18% to 63%, so the true gain could be below the 30% target. Reranking did not help and is left out.

## Launch setting

**Chosen: the self-checking agent, with a person checking every released answer.** Under the starting assumptions it is the cheapest of the ways compared.

| Way of working | Assumed cost per question |
| --- | --- |
| Agent, every answer checked | $5.39 |
| Agent, only risky answers checked | $5.57 |
| Two-way search, every answer checked | $5.58 |
| Agent, nothing checked | $6.20 |
| Two-way search, nothing checked | $8.03 |
| No AI, a person finds every answer | $12.00 |

The first three are too close to separate. Agent against two-way search, both fully checked, is 3.5% cheaper with a range from 8.0% cheaper to 1.2% dearer.

**Assumptions:** a wrong answer costs $100, analyst time costs $50 an hour, a check takes 3 minutes and finding a figure by hand takes 12. A check notices 90% of wrong answers, and a person working alone is wrong 2% of the time.

**When to check only risky answers.** A risk score sends the riskiest answers to a person. On the final questions it caught 44% of the agent's wrong answers (range 28% to 61%) by checking 19% of them. That beats chance, but it leaves more than half uncaught. It saves money only when errors are cheap or checks are slow: in 7 of 23 scenarios it cost less than both checking everything and checking nothing.

## Requirements

| Requirement | Status |
| --- | --- |
| Every released answer shows its figures, pages and sum | Built in the agent |
| Unanswered questions carry a reason for the person | Built in the agent |
| The report year used is shown beside the answer | Needed: wrong year is the most common mistake (14 of 34) |
| A risk flag is shown, never a "safe" label | Needed: 14 of 34 wrong answers were in the two lowest-risk fifths |
| Each check by a person is recorded as right or wrong | Needed to measure the pilot |

## Success and guardrail metrics

The pilot limits below are proposals, not results.

| Metric | Type | Test result | Proposed pilot limit |
| --- | --- | --- | --- |
| Answerable questions answered | Success | 93.8% | At least 80% |
| Minutes saved per question | Success | Not measured | Measure first, then set |
| Wrong, of answers released | Guardrail | 4.5% (2.8 to 6.3) | Pause above 6.3% |
| Correct refusals when the page is missing | Guardrail | 88.8% (82.3 to 94.3) | At least 82% |
| Released answers citing the right page | Guardrail | 93.9% (91.8 to 95.9) | At least 92% |
| AI cost per question | Guardrail | $0.010 | Under $0.02 |
| Typical time per answer | Guardrail | 7.1 seconds | Under 15 seconds |

## Go or no-go

**Go now:** a supervised pilot, with every released answer checked and recorded.

**Go to checking only risky answers** when all three hold:

- At least 500 pilot answers have been checked by people.
- The risk score, refitted on part of them, catches at least 80% of wrong answers on the rest.
- The real cost of errors and checks is known, and the cost model still favours it.

**Stop** if the wrong share stays above 6.3% over 500 checked answers, or if checking takes as long as finding the figure by hand.

## Risks

| Risk | Response |
| --- | --- |
| The checks repeat the writer's mistake: 27 of 34 wrong answers passed with no objection | A person checks every answer |
| People stop checking carefully because most answers are right | Slip in known wrong answers and track how many are noticed |
| Test answer keys were reviewed by AI only | Have a person check a sample before quoting results outside |
| Real questions are vaguer than the test, which usually names company and year | Measure on real questions in the pilot |

## Open questions

- What does a wrong figure really cost the first team to use this?
- How long does a check take in practice?
- How often do real questions have no answer in the reports? The test set it at one in five.

Questions and pages: [T²-RAGBench](https://huggingface.co/datasets/G4KMU/t2-ragbench) (FinQA part), CC BY 4.0.
