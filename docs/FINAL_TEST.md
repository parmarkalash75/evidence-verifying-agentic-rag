# Final test

30 December 2026. 981 locked questions, every version run once. Rules, written beforehand: `questions/FINAL_TEST_RULES.md`.

## Result

**Both targets were met.** The self-checking version (`agent3`) gave 43% fewer wrong answers than basic RAG and answered 94% of answerable questions. The targets were at least 30% fewer and at least 80% answered.

The gain is clear: its 95% range is 18% to 63% fewer wrong answers, wholly on the right side of zero. The range also includes gains smaller than 30%, so **the true gain could be below the target** even though the measured one is above it.

| 981 questions | Basic RAG | Plus labels | Plus two-way search | Plus reranking | Self-checking (`agent3`) |
| --- | --- | --- | --- | --- | --- |
| Wrong answers | 60 (6.1%) | 56 (5.7%) | 55 (5.6%) | 57 (5.8%) | **34 (3.5%)** |
| 95% range | 4.6 to 7.6 | 4.2 to 7.3 | 4.1 to 7.3 | 4.1 to 7.6 | 2.2 to 4.8 |
| Coverage, of 785 answerable | 66.9% | 89.9% | 95.0% | 91.6% | 93.8% |
| Right answers, of 785 | 61.3% | 85.0% | 90.4% | 86.9% | 91.2% |
| Wrong, of answers given | 10.9% | 7.6% | 7.0% | 7.6% | 4.5% |
| Correct refusals, of 196 with the page taken out | 86.2% | 83.2% | 81.1% | 82.7% | 88.8% |
| Cites the right page | 84.8% | 90.4% | 91.7% | 89.8% | 93.9% |
| Right page in the top three | 59.2% | 85.1% | 91.6% | 86.9% | searches again |
| Cost per question | $0.0005 | $0.0005 | $0.0004 | $0.0004 | $0.0101 |
| Seconds, median | 1.5 | 1.7 | 1.8 | 1.7 | 7.1 |

| `agent3` against | Change in wrong answers | 95% range | In points |
| --- | --- | --- | --- |
| Basic RAG | -43% | -63% to -18% | -2.7 (-4.3 to -0.9) |
| Labels | -39% | -56% to -22% | -2.2 (-3.4 to -1.1) |
| Two-way search | -38% | -55% to -21% | -2.1 (-3.4 to -1.0) |
| Reranking | -40% | -59% to -16% | -2.3 (-3.9 to -0.8) |

Every range redraws whole pages. To work it out again from the saved answers: `scripts/reproduce.py`. Full table: `results/final_test.csv`. Every verdict: `results/final_test_verdicts.csv`.

## What each part added

- **Labels and two-way search** made the system answer far more questions (67% to 95%). They barely changed the number of wrong answers.
- **Reranking did not help.** It found the right page less often than two-way search alone.
- **Self-checking** is what cut wrong answers.
- **The stronger second checker added little that can be proved.** GPT-6 Luna alone would have released 38 wrong answers with 95.3% coverage. GPT-6.2 Sol took that to 34 with 93.8%. Most of the cost per question is Sol's.
- **The checks are far from perfect.** 18 of 50 wrong first drafts were not released as wrong. 26 of 710 right first drafts were lost.

## All fresh sets for the self-checking agent

| Set | Version | Wrong, against basic RAG | Change | Coverage |
| --- | --- | --- | --- | --- |
| Check, 364 | `agent2` | 20 against 27 | -26%, could be luck | 94% |
| Confirm, 534 | `agent3` | 14 against 36 | -61% | 92% |
| **Final, 981** | `agent3` | **34 against 60** | **-43%** | **94%** |

The final number is the one to quote.

## How the run went

- Nothing was scored until all five versions had an answer to every question. No key, question, prompt or rule changed after the first call. The fingerprints of all ten locked files matched just before the first call.
- OpenAI's limit on tokens per minute stopped 117 reranking, 112 two-way and 172 `agent3` questions before they had an answer. They were asked again. No saved answer was replaced.
- A time limit on the program cut off the first two versions part way. Up to about 20 answers in progress were lost unseen, and those questions were asked again.
- Cost: $11.71 for this test, $24.79 for the whole project, by our own count of tokens. The few calls cut off above may not be counted.

## Limits

- **Only AI has reviewed the final questions.** No person has checked them. Some "wrong" marks may be faulty keys.
- One run each. How much the scores move between runs was not measured.
- One dataset. Its questions usually name the company and year.
- Times were measured while many questions ran at once.
- While the run was prepared, the AI preparing it saw short reasons for final questions that had been removed. They were no longer in the set, and `agent3` was already frozen.
- **Known bug in the tested version.** When a figure went from a loss to a profit, `agent3` can give the percentage change the wrong sign. It was found after the test, on a practice question. The results above are not rescored. The service runs a newer version with this fixed, `agent3.1`, which has not been through this test. See [SERVICE.md](SERVICE.md).
