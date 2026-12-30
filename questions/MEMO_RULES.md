# Rules for the company memos

Written on 30 December 2026, before the system read any of these reports. Changes after the first run are listed at the end.

**The decision each memo serves (an assumption):** should a large company sign a five-year outsourcing contract with this supplier? This is a demonstration, not investment advice.

**Companies:** Accenture, Cognizant, DXC, Infosys, Wipro. Same business, so the figures can be compared. They differ in size, growth, debt, currency (Wipro reports in rupees), year end and accounting rules (US rules for three, international rules for two), which tests the checks. Kalash can change the list.

**Reports:** the latest annual report of each in the source below. Accenture's year to August 2026 is newer, but the source stops at 16 September 2026.

**Terms:** the SEC says "EDGAR public filing content are free to access and reuse" (sec.gov, Webmaster FAQ, read 30 December 2026). The text comes from the KL3M EDGAR 10-K dataset by the ALEA Institute on Hugging Face, CC BY 4.0, because this machine cannot reach sec.gov. No SEC logo is used.

**The system:** `agent3` as in the final test; `agent.py` is not changed. It searches one company's report at a time.

**Questions:** the 15 in `src/ragsearch/reports.py`, the same for each company. Some reports do not give an answer (top ten clients, attrition), so handing those over is right.

**Rating.** Thresholds are Claude's assumptions, not an industry standard. Claude had already seen parts of the financial statements when setting them.

| Area | Strong | Watch | Weak |
| --- | --- | --- | --- |
| Growth: revenue, latest year | 5% or more | 0% to 5% | falling |
| Profitability: operating margin | 15% or more | 8% to 15% | under 8%; one step lower if it fell over 2 points |
| Debt: the worse of debt to equity, and interest cover | up to 0.5; 8 or more | up to 1.0; 3 to 8 | above 1.0; under 3 |
| Risk: the worse of current ratio, and share of revenue from America | 1.5 or more; up to 60% | 1.0 to 1.5; up to 75% | under 1.0; above 75% |

Two or more unknown areas: not enough evidence. Two or more weak: do not rely on as sole supplier. One weak or unknown, or fewer than three strong: go ahead with conditions. Otherwise: go ahead.

**What is measured**

- *Answers:* right, wrong or handed over, against `memo_key.csv`, written from the reports before the run. Right means within 0.1 points for a percentage, or 0.5% for other numbers.
- DXC prints no operating income line. The key works it out from revenue less the four operating cost lines. Its "segment profit" ($970 million) leaves out restructuring and other costs, so using it counts as wrong. Handing over also counts as right there.
- *Figures traced:* of all figures in the finished memos, the share where every input is printed on the page named, its quote is there word for word, and the sum gives the number shown. Rating thresholds and dates are not counted.
- *Minutes per memo:* clock time from the report's text to the finished PDF.
- Every company and question is reported. No answer is run again because it was wrong.

## Changes after the first run

The first run is kept in `results/memos/first_version/`. The 15 answers per company were **not** asked again.

1. **Four faults in the key, found by reading every answer marked wrong.** This favours the system, so both scores are reported.
   - DXC, debt and debt to equity: the question leaves out leases, but the key's $3,552 million included $174 million of finance leases. Now $3,378 million.
   - Wipro, ten largest clients: the key said "not in report". Page 9 of the text gives 23.7%.
   - Accenture, debt and debt to equity: the same lease mistake, and this one counts against the system. "Other" debt is "primarily" finance leases with no exact split, so the key is now the notes and commercial paper, $5,067 million. Handing over the ratio also counts as right.
2. **Risks.** The first version kept 4 of 15, because quotes were stitched together or statements said more than their quote. It now offers five, must copy one unbroken quote, and keeps the first three that pass.
3. **Wording.** The writer is told which region the revenue share is for, and may say "ten largest clients".
4. **A new warning** when the report prints a second revenue total close to the one used. It was added because of Wipro, whose memo uses segment revenue (928,093 million rupees, which counts foreign exchange gains) and not the income statement's 926,240 million. The first form of this warning compared answers with each other and missed that case, so it was replaced.
