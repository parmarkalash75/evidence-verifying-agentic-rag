# Decisions, failures and fixes

All work up to version 1 was done on 29 and 30 December 2026. This is a shortened record made from notes kept at the time. The rule files in `questions/` were written before the step they govern and are kept as they were, with later additions dated. Only the approval note was shortened.

## Decisions that shaped the result

| Decision | Why |
| --- | --- |
| Rules and random seeds were written before questions were drawn | So that no choice could follow a result |
| The checker is plain code, frozen before the final questions were opened | An AI judge can share the mistakes of the AI it judges |
| Every question was reviewed against its page, and changes are published | 118 of the 981 kept final questions had a wrong stored answer in the dataset |
| One question in five has its page taken out | "I don't know" has to be the right answer sometimes |
| Basic RAG may say "I don't know" | Forbidding it would make the baseline weak on purpose |
| The final set grew from 500 to about 1,000 before any system ran on it | Basic RAG makes few mistakes, so 500 could be too few to show a gain |
| Final ranges redraw whole pages, not single questions | The 981 questions share 374 pages, so they are not 981 separate pieces of evidence |
| The writer comes from a different company than the AI that reviewed the keys | So they are less likely to share blind spots |
| The tested version stays frozen, and its bug is reported | Fixing it and keeping the score would describe a system that was never tested |

## What failed, and what was done

| What happened | What was done |
| --- | --- |
| The first self-checking version met its targets on practice questions, but not on 364 fresh ones (20 wrong against 27; could be luck) | Reported as the more trustworthy result. The cause: the checker was the same model as the writer and repeated its mistakes |
| A stronger second checker looked good on questions already seen | Not accepted as proof. New questions and rules were prepared, and it was tested once on 534 of them |
| Removing "faulty" keys after seeing the answers made the agent look 68% better | Thrown out as unfair. Every later question set was reviewed before any system ran on it |
| Reranking did not help, on practice or in the final test | Reported, and left out |
| The hand check found that a wrong sign was accepted when one company is compared with an index | The answer key was fixed: 2 practice and 4 final questions, before any system ran |
| The risk score did worse on the final answers than in development (44% caught against about 67%) | Reported. It was not refitted |
| The cost model did not support the hoped-for saving from checking only risky answers | Reported, with the 7 of 23 scenarios where it does pay |
| From a loss to a profit, the agent gave the percentage change the wrong sign | Found after the final test. Fixed in the service as `agent3.1`, which has not been through the test |
| The first company memos kept only 4 of 15 risks, because quotes were stitched together | That step was rewritten and 14 were kept. The figures were not asked again |
| The memo answer key had mistakes for three companies | Corrected after the run, and both scores are given: 58 of 62, then 60 of 62 |
| Accenture's debt was traced to its source and still wrong | Reported: traced does not mean right |
| Four runs side by side each counted only their own spending | The counter now reads the shared record before every call |
| OpenAI's limit on tokens per minute stopped 401 final-test questions before they had an answer | Asked again. No saved answer was replaced |
| Newer question files were overwritten with older ones | Restored the same day, before any system had used them |

## Second review of the final questions

All 1,000 were checked again before any system ran on them: 978 unchanged, 3 corrected, 19 removed. "Order" is the row in `questions/final_order.csv`.

Corrected:

| Order | Reason |
| --- | --- |
| 264 | Page states the 2017 figure, key worked it back from a rounded percentage. |
| 599 | Total restructuring charges are 7819, key divided by one row, 6304. |
| 1065 | Text gives 57100 square feet used by the company, key used 57800. |

Removed:

| Order | Rule | Reason |
| --- | --- | --- |
| 231 | B: two fair readings | Share of the costs, or the costs as a share of the notes. |
| 232 | C: contradicts the page | Asks for long-term debt, the figures are long-term assets under management. |
| 239 | B: two fair readings | Two totals on the page both fit, non-core assets only or all long-lived assets. |
| 317 | B: two fair readings | The variance is 12.9 in the table, the text gives a 19.4 yearly increase. |
| 348 | B: two fair readings | Per share value or total value. |
| 358 | B: two fair readings | Total change, or only additions less write-offs, acquisitions make them differ. |
| 486 | B: two fair readings | Two totals on the page both fit, non-core assets only or all long-lived assets. |
| 544 | B: two fair readings | 0 from the rounded text, 44 million from the table. |
| 634 | B: two fair readings | Dollars or percent, same wording as removed question 383. |
| 682 | B: two fair readings | Change in the balances or only in the unfunded commitments. |
| 696 | B: two fair readings | Dollars or percent, same wording as removed question 383. |
| 703 | C: contradicts the page | The debt was issued in 2008, the question puts it in 2009. |
| 816 | A: page lacks what is needed | The income taxes payable balance is not on the page. |
| 895 | A: page lacks what is needed | The two asset balances are not on the page, only one adjustment to them. |
| 896 | A: page lacks what is needed | The 45% belongs to another segment whose sales are not on the page. |
| 960 | B: two fair readings | Dollars or percent, same wording as removed question 383. |
| 994 | B: two fair readings | Contractual maturities show nothing due in 2017, 175 is only classed as current by intent. |
| 1095 | A: page lacks what is needed | Consolidated sales are not on the page, rounded percentages are too rough. |
| 1125 | B: two fair readings | Combined rows for states, so more than one count, same table as removed question 114. |

## Cost

$25.86 of a $40 limit, by our own count of tokens. It has not been compared with the OpenAI bill. Every call is in `results/spending.csv`.
