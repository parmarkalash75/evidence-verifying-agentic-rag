# Milestone 4: how good are basic RAG's answers?

30 December 2026. Measured on the 200 practice questions with GPT-6 Luna, one run per version. The final questions were not opened. The rules were written first: `questions/ANSWER_RULES.md`. Full numbers: `results/practice_answers.csv`; every answer and verdict: `results/practice_verdicts.csv`.

## The baseline

**Basic RAG gave a wrong answer to 16 of 200 questions: 8.0% (95% range 4.5 to 12.0).** It answered 61% of the answerable questions and got 54% of them right. Where it answered at all, 15.4% of its answers were wrong (16 of 104).

It is mostly not wrong but silent. The right page was missing from its three pages for 77 of the 160 answerable questions. In those cases it said "I don't know" 61 times, was wrong 8 times and right 8 times.

## Every version

| | Wrong answers, of 200 | Coverage, of 160 | Right, of 160 | Correct refusals, of 40 | Cites the right page |
| --- | --- | --- | --- | --- | --- |
| Basic RAG | 8.0% (4.5 to 12.0) | 61.3% (53.8 to 68.8) | 53.8% (46.2 to 61.9) | 85.0% (72.5 to 95.0) | 82.7% (74.5 to 89.8) |
| Plus labels | 7.0% (3.5 to 10.5) | 87.5% (81.9 to 92.5) | 81.2% (75.0 to 86.9) | 85.0% (72.5 to 95.0) | 89.3% (84.3 to 94.3) |
| Plus two-way search | 6.5% (3.5 to 10.0) | 91.9% (87.5 to 95.6) | 87.5% (81.9 to 92.5) | 77.5% (65.0 to 90.0) | 92.5% (87.8 to 96.6) |
| Plus reranking | 8.0% (4.5 to 12.0) | 91.2% (86.9 to 95.6) | 85.0% (79.4 to 90.6) | 77.5% (65.0 to 90.0) | 92.5% (88.4 to 96.6) |
| Right page given (160 questions) | 3.1% (0.6 to 6.2) | 98.8% (96.9 to 100.0) | 95.6% (92.5 to 98.8) | not asked | 93.7% (89.2 to 97.5) |

Change in wrong answers, compared question by question, in points:

| | Against basic RAG | Against labels |
| --- | --- | --- |
| Plus labels | -1.0 (-5.0 to +2.5) | |
| Plus two-way search | -1.5 (-5.0 to +2.0) | -0.5 (-3.0 to +2.0) |
| Plus reranking | +0.0 (-4.5 to +4.0) | +1.0 (-1.5 to +3.5) |

## What this shows

- **Better search buys more answers, not clearly fewer wrong ones.** Labels and two-way search raise coverage from 61% to 92%. No version's change in wrong answers can be told apart from luck.
- **Reranking did not help here.** It found the right page less often than two-way search (87.5% against 90.0%) and gave three more wrong answers. The difference is small enough to be luck.
- **Taken-out pages are the weak spot.** They are a fifth of the questions, but give 6 of the 13 wrong answers with two-way search. In all six, the model used a report from the same company but another year. Checking the year is something a self-checking step could catch.
- **The handoff's starting assumption is weaker than expected.** It says ordinary RAG answers even when it found the wrong page. This model, told that it may say "I don't know", usually does so.

## What it means for milestone 5

- The target of 30% fewer wrong answers than basic RAG means 11 or fewer of 200, while answering at least 80%. Two-way search alone is at 13 with 92% coverage, so the gap is small.
- **Small counts make this hard to prove.** On 500 final questions, 8% is about 40 wrong answers and 30% fewer is 28. The margin of error may come close to including no change.
- The better comparison for self-checking is against two-way search, the version it will be built on.

## Doubtful answer keys, found while reading the wrong answers

Nothing was changed, because fixing the key after seeing a system's answers favours that system. The scores above use the key as it was.

| Question | Key | Systems said | Why doubtful |
| --- | --- | --- | --- |
| finqa_dev_183 | 1.88% | 2% | The report itself says 2%; the checker wants two digits |
| finqa_dev_558 | 0.75 | 7.875 | The question names two acquisitions; the key uses one |
| finqa_dev_794 | 48.8% | 34.4% | The question asks for both kinds of obligation; the key uses one |

If all three were accepted, wrong answers would be: basic 14 (7.0%), labels 11, two-way 10, reranking 13, right page given 3. The final set was reviewed the same way, so it probably holds a few such keys too. Only wrong answers were read closely, so a key that is wrong in a system's favour would not have been noticed.

## Cost

| | Real | Estimated in milestone 3 |
| --- | --- | --- |
| Basic RAG, 200 questions | $0.096 | |
| One answer | $0.0005 | $0.00135 |
| Everything so far (967 calls) | $0.41 | |

Answers were shorter than assumed: about 190 tokens each, against 1,500. Every call is in `results/spending.csv`, computed from the token counts OpenAI returns and its listed prices. It has not been compared with the OpenAI bill.

Typical time per answer: 1.5 to 1.7 seconds.

## Limits

- One run each. The model does not always give the same answer twice; how much the scores move between runs was not measured.
- Basic RAG gets no company or year on its pages, neither in the search nor when answering. That is what the labels add.
- 200 questions, one dataset, one model, and questions that usually name the company and year.
