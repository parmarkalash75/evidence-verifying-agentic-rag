# Risk score and cost model: rules, written before the final answers were used

Written on 30 December 2026. At this point the score had been fitted on practice, check and confirm answers. No single final answer had been scored, sorted or read for this work.

**What was already known.** The final test's overall results (`FINAL_TEST.md`), such as 34 wrong answers of 758 released by `agent3`. The saved layout of two or three final records was also seen. Neither was used to choose anything here.

## Risk score
- **What it scores:** answers that were released. Refused questions go to a person anyway.
- **Two scores, same method:** one for `agent3` (the main one), one for plain two-way search.
- **Fitted on:** `agent3`: 833 released answers, 36 wrong (practice and check answers of `agent2`, without those GPT-6.2 Sol objected to in its check-set trial, and confirm answers of `agent3`). Two-way search: 878 released, 62 wrong. The tuning set is left out because nobody reviewed its answer keys.
- **Method:** logistic regression. Six groups of warning signs were compared for each score by 5-fold checks repeated 20 times, with questions on one page kept together. All are in `results/risk_candidates.csv`. The smallest group close to the best was chosen, so its development numbers flatter it a little.
- **Signs for `agent3`:** how many of the three simpler versions gave a different answer; how many gave none; the answer is not a percentage; it did not use exactly two figures. **For two-way search:** the same first three, with two simpler versions, and the cited page's report year is not in the question.
- **Cost of the signs:** the simpler versions must run too. That adds their AI cost, which the cost model counts.
- **Cutoff:** set on development answers so that about a fifth are sent to a person. Saved in `risk_model.json`.

## Test, once, on the saved final answers
Reported whatever it says: share sent to a person, share of wrong answers caught, and caught above chance, each with a 95% range that redraws whole pages (5,000 redraws, seed 1). The score is called **useful** only if the range of "caught above chance" is wholly above zero. It is always shown beside the simple rule "check it if another version gives a different answer". Expected against actual wrong answers are shown by fifths.

## Cost model
- **Measured:** results, AI cost, risk. **Assumed, not measured:** base case is $100 per wrong answer used, $50 per hour of analyst time, 3 minutes to check an answer, 12 minutes to find one by hand, a check notices 90% of wrong answers, a person working alone is wrong 2% of the time.
- **Which answers are checked:** those whose risk is above the break-even point, worked out from the assumptions alone: cost of a check / (share noticed x (error cost - cost of redoing it)). It is never fitted to the final answers.
- **Scenarios, fixed now:** error cost $25, 50, 100, 250, 500, 1,000 with checks of 1.5, 3 and 6 minutes (18), plus five changes to the other assumptions. All 23 are reported, including those where the risk score saves nothing.
- One question in five in the set has no answer page. Real use may differ, and that changes how much work goes to people.

## Fingerprints (first 12 characters of SHA-256)
- `risk_model.json` 2fc9f0f6cdc2
- `risk_score.py` e0011c31019f
- `signals.py` 58ac51dc7a50
- `cost_model.py` c6c280524d80
- `build_database.py` 0f709c810a79
