# Milestone 5: does the self-checking agent work?

30 December 2026. One run per version. GPT-6 Luna writes and checks; `agent3` adds GPT-6.2 Sol as a second checker. The final questions were not opened. Rules, written before each step: `questions/SELF_CHECK_RULES.md`.

## Short answer

**Yes, on new questions, once a stronger model checks the answers as well.** `agent3` met both targets on 534 questions no system had seen, under rules and answer keys fixed beforehand (`questions/CONFIRM_RULES.md`). The first version, `agent2`, had not: its gain on fresh questions could have been luck. This is not the final test.

| 534 new questions | Basic RAG | Plus labels | Plus two-way search | `agent3` |
| --- | --- | --- | --- | --- |
| Wrong answers | 36 (6.7%) | 32 (6.0%) | 30 (5.6%) | **14 (2.6%)** |
| Coverage, of 429 answerable | 72% | 91% | 94% | 92% |
| Wrong, of answers given | 11.0% | 7.8% | 7.0% | 3.5% |
| Wrong on the 105 with the page taken out | 13 | 8 | 10 | 1 |
| Cost per question | $0.0005 | $0.0005 | $0.0004 | $0.0101 |
| Seconds, median | 1.6 | 1.6 | 1.7 | 7.1 |

| `agent3` against | Change in wrong answers | 95% range, in points |
| --- | --- | --- |
| Basic RAG | -61%; -4.1 points | -6.2 to -2.1 |
| Labels | -56%; -3.4 points | -5.1 to -1.9 |
| Two-way search | -53%; -3.0 points | -4.7 to -1.5 |

Targets were at least 30% fewer wrong answers than basic RAG, with the range below zero, and at least 80% coverage.

**Most of the gain here did not come from the stronger checker.** The same run shows what GPT-6 Luna alone would have released: 18 wrong and 94% coverage. GPT-6.2 Sol took that to 14, a change that could be luck (-0.7 points, -1.7 to +0.2). It objected to 17 answers: 7 wrong and 10 right. Of the wrong ones, 3 were refused, 2 put right and 2 stayed wrong. Of the right ones, 3 stayed right, 6 were refused and 1 became wrong. Sol is about 83% of the cost of `agent3`.

**Luna alone did better here than on the check set** (half the wrong answers of basic RAG, against a quarter fewer before). The two sets differ by chance and in their questions, so expect the final result to fall somewhere around these, not to repeat 61%.

Some of the 14 wrong marks may be faulty keys that the review missed. Nothing was changed after the run. Files: `results/confirm_self_check.csv`, `results/confirm_details.csv`.

## The first version, `agent2`

**Targets met on the 200 practice questions, but not confirmed on fresh ones.** On 364 questions it had never been adjusted on, it did no better than plain two-way search.

| Wrong answers | Basic RAG | Plus labels | Plus two-way search | Self-checking (`agent2`) | Against basic RAG |
| --- | --- | --- | --- | --- | --- |
| Practice, 200 | 16 (8.0%) | 14 (7.0%) | 13 (6.5%) | **7 (3.5%)** | -56%; -4.5 points (-8.0 to -1.0) |
| Fresh check set, 364 | 27 (7.4%) | 20 (5.5%) | 19 (5.2%) | **20 (5.5%)** | -26%; -1.9 points (-4.4 to +0.5) |

| Coverage | Basic RAG | Plus labels | Plus two-way search | Self-checking |
| --- | --- | --- | --- | --- |
| Practice, of 160 | 61% | 88% | 92% | 94% |
| Check set, of 297 | 66% | 89% | 96% | 94% |

| Wrong, of answers given | Basic RAG | Plus labels | Plus two-way search | Self-checking |
| --- | --- | --- | --- | --- |
| Practice | 15.4% | 9.6% | 8.3% | 4.6% |
| Check set | 12.7% | 7.2% | 6.4% | 7.0% |

Every measure with its range: `results/practice_self_check.csv`, `results/check_self_check.csv`.

**Which result to trust.** The check set. The practice set's wrong answers had been read before the agent was designed (milestone 4), so it was built with those mistakes in mind. The check set had not been seen by any system.

## How it works

LangGraph runs these steps (`src/ragsearch/agent.py`):

1. **Search** with labels and two-way search.
2. **Draft.** The model lists each figure with its page and a quote, and writes a formula. A calculator does the sum.
3. **Check figures.** Plain code confirms each figure is printed on the page it names.
4. **Check evidence.** A second AI call judges company, period, item, formula, and whether the page holds it at all.
5. **Decide.** Release the answer, search again (twice at most), or pass it to a person with the reason.

## Why the gain is small: the checker agrees with the writer's mistakes

| | Practice | Check set |
| --- | --- | --- |
| Wrong first drafts not released as wrong | 2 of 8 | 3 of 22 |
| Right first drafts not released as right | 5 of 140 | 13 of 270 |

The writer and the checker are the same model. When it misreads a table, it usually misreads it the same way twice. On the check set, 18 of the agent's 20 wrong answers were also wrong with two-way search. Milestone 3 named this risk.

## Trial of a stronger checker (approved in milestone 3)

GPT-6.2 Sol looked once more at all 287 answers the agent released on the check set.

| | Luna checks only | Sol checks as well |
| --- | --- | --- |
| Wrong answers, of 364 | 20 | **15** |
| Against basic RAG (27) | -26% | -44%; -3.3 points (-5.8 to -0.8) |
| Against two-way search (19) | +5% | -21%; -1.1 points (-2.7 to +0.3) |
| Coverage | 94% | 91% |
| Right answers wrongly held back | | 6 of 267 |

**This was a lead, not proof,** because it was tried after the check set's results were known. The 534 new questions above are the proper test. It cost about 1 cent per answer checked, against 0.15 cents for everything else.

## Every version tried

| Version | Set | Wrong | Coverage | Note |
| --- | --- | --- | --- | --- |
| Basic RAG / labels / two-way | tuning, 400 | 58 / 67 / 72 | 65% / 88% / 93% | unreviewed keys |
| `agent1` | tuning, 400 | 48 | 84% | below the 85% line set beforehand |
| `agent2` | tuning, 400 | 55 | 89% | chosen by the written rule |
| `agent2` | check, 364 | 20 | 94% | run once |
| `agent2` | practice, 200 | 7 | 94% | run once |
| `agent2` plus Sol | check, 364 | 15 | 91% | exploratory |
| Basic RAG / labels / two-way | confirm, 534 | 36 / 32 / 30 | 72% / 91% / 94% | run once |
| `agent3` | confirm, 534 | 14 | 92% | run once |

`agent2` differs from `agent1` in clearer instructions, telling the writer what was wrong with its last try, and correcting page numbers. Both used the same model.

## Mistakes made in this milestone

- **A flattering number that was wrong.** On the tuning set, removing the keys that looked faulty made `agent2` seem 68% better than basic RAG (6 wrong against 19). Those keys were judged after seeing the answers, which favours the system. The check set was therefore reviewed before any system ran on it, and that gain did not appear.
- **One wrong key was missed** in the check review (`finqa_train_4096`: the key says no, the right answer is yes). All four versions were marked wrong for it. The score is left as it was.
- **Old files were copied over newer ones,** including the final question files. They were restored the same day. Nothing had run on them.

## Cost

**$13.08 for the whole project so far**, by our own count of tokens, not compared with the OpenAI bill. This milestone took $12.67: $6.44 for the first part, of which $3.00 was the Sol trial, and $6.23 for `agent3` and its test.

## Limits

- One run each. How much the scores move between runs was not measured.
- Only AI reviewed the check set; no person has. 36 of 400 questions were removed and 47 keys corrected (`questions/check_changes.csv`). On the new set, 66 of 600 were removed and 91 corrected (`questions/confirm_changes.csv`).
- Ranges here resample questions. The check set has one question per page, so they are independent; practice questions sometimes share a page.
- One dataset, and questions that usually name the company and year.
