# Milestone 7: errors, risk score and cost

30 December 2026. Uses saved answers only. No AI was called and nothing was spent. The risk score, cutoffs, cost assumptions and scenarios were fixed in `RISK_RULES.md` before the final answers were used.

Product document: [PRD.md](../docs/PRD.md)

## Short answer

- **The risk score works, but not well enough to clear answers as safe.** By sending 19% of the agent's answers to a person it catches 44% of the wrong ones (95% range 28% to 61%).
- **Checking every answer was cheapest under the starting assumptions.** The risk score did not save money there: +3.3% against checking everything (range -10.0% to +17.1%).
- **It pays when errors are cheap or checks are slow.** For the agent it cost less than both checking everything and checking nothing in 7 of the 23 scenarios.
- **The agent's most common mistake is the right company in the wrong year:** 14 of its 34 wrong answers.

## Risk score, tested once on the final answers

| | Answers | Wrong | Sent to a person | Wrong answers caught | Above chance, points |
| --- | --- | --- | --- | --- | --- |
| Agent, risk score | 758 | 34 | 144 (19.0%) | 15 (44.1%; 28.2 to 61.0) | 25.1 (9.5 to 41.8) |
| Agent, simple rule | 758 | 34 | 58 (7.7%) | 9 (26.5%; 12.0 to 43.8) | 18.8 (5.0 to 35.8) |
| Two-way search, risk score | 783 | 55 | 161 (20.6%) | 29 (52.7%; 40.0 to 65.9) | 32.2 (19.9 to 44.8) |
| Two-way search, simple rule | 783 | 55 | 47 (6.0%) | 14 (25.5%; 14.3 to 38.5) | 19.5 (8.9 to 31.6) |

The simple rule is "check it if another version gives a different answer". Both scores are "useful" by the rule set beforehand.

- **The agent's score did worse than in development:** 44% caught against about 67%, and ranking quality 0.61 against 0.78 (0.5 is chance). It was fitted on 36 wrong answers, which is few.
- **It cannot tell safe from fairly safe.** 14 of the agent's 34 wrong answers were in the two fifths it called least risky, where it expected 6.
- **At the same number of checks it barely beats the simple rule** for the agent (30.7% against 26.5%) and only equals it for two-way search. What it adds is an order for checking more answers than the simple rule flags.
- The two-way score held up: ranking quality 0.74, against 0.73 in development.

## Where the errors come from (SQL)

4,905 final decisions: 981 questions, five versions. Queries: `queries.sql`. Answers: `results/sql/`.

- **27 of the agent's 34 wrong answers were wrong in the first draft and no check objected.** One right first draft was turned into a wrong answer.
- **The mistakes are shared.** 23 of the 34 are on questions that at least three of the other four versions also got wrong. That fits hard questions, a shared model, or faulty answer keys; this analysis cannot tell which.
- **A missing page nearly triples the agent's error rate:** 7.1% of questions with the page taken out, 2.5% of the rest.
- **The checks also stop right answers.** Luna objected 104 times, 64 of them to a right draft. Sol objected 21 times, 12 of them to a right draft. Many were put right on the next try.
- **Two-way search got 55 wrong.** The agent put 11 right, refused 15 and still got 29 wrong. It got 5 others wrong that two-way search had right or refused.
- **Mistakes cluster:** 7 pages hold 14 of the 34.
- **85% of the agent's cost is the second checker,** whose own effect is not proven ([FINAL_TEST.md](../docs/FINAL_TEST.md)).

## Cost model

**Assumed, not measured:** a wrong answer costs $100, analyst time $50 an hour, 3 minutes to check, 12 minutes to find by hand, a check notices 90% of wrong answers, a person alone is wrong 2% of the time. **Measured:** right, wrong and refused answers, and AI cost.

| Way of working | $ per question |
| --- | --- |
| Agent, check every answer | 5.39 |
| Agent, check risky answers (38%) | 5.57 |
| Two-way search, check every answer | 5.58 |
| Agent, check nothing | 6.20 |
| Two-way search, check nothing | 8.03 |
| Basic RAG, check nothing | 11.36 |
| No AI | 12.00 |

All 13 ways: `results/cost_final_base.csv`. All 23 scenarios: `results/cost_final_scenarios.csv`.

- People's time and errors are nearly all of the cost. AI is about 1 cent.
- **The risk score against checking nothing:** 10.3% cheaper for the agent (range 0.8% to 18.5%), 30.4% for two-way search (18.9% to 38.8%).
- **Error cost decides.** With 3-minute checks, checking only risky answers wins at $25 and $50 per error. From $100 up, checking everything wins.
- **Added after seeing the results, so a description and not a test** (`results/extra_comparisons.csv`): with every answer checked, the agent costs 55% less than no AI (51% to 59%), and 3.5% less than two-way search (8.0% less to 1.2% more, so not proven).

## Limits

- The overall final results were known before the score was fitted. No single final answer was used.
- Only AI has reviewed the answer keys, so some "wrong" marks may be faulty.
- The score needs the three simpler versions to run too, about $0.0013 more per question.
- One question in five had its page taken out. A different share changes how much work goes to people.
- One dataset and one run per version.

## Run it

```
cd analysis
uv sync
uv run python build_database.py --final
uv run python run_sql.py
uv run streamlit run dashboard.py
uv run pytest
```

`risk_score.py fit` and `test`, then `cost_model.py`, rebuild the other results. This folder has its own environment because Streamlit needs an older `pyarrow` than the main project. `uv run pytest` needs `decisions.db`, which the second command builds.
