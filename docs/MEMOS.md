# Company assessment memos

30 December 2026. Five two-page memos and a one-page comparison, made by the system from full annual reports. Rules, written before the first run: `questions/MEMO_RULES.md`. PDFs: `results/memos/pdf/`.

**The question each memo answers (an assumption):** should a large company sign a five-year outsourcing contract with this supplier? A demonstration, not investment advice.

## Result

| Company | Recommendation | Growth | Profitability | Debt | Risk |
| --- | --- | --- | --- | --- | --- |
| Cognizant | Go ahead | strong | strong | strong | watch |
| Infosys | Go ahead | watch | strong | strong | strong |
| Wipro | Go ahead | watch | strong | strong | strong |
| Accenture | Go ahead with conditions | strong | watch | strong | watch |
| DXC | Do not rely on as sole supplier | weak | unknown | weak | watch |

The ratings follow thresholds chosen for this project, not an industry standard. Accenture's margin, 14.7%, is just under the 15% line, so a small change in that line would make it "go ahead".

| Measured | Result |
| --- | --- |
| Time per memo, report text to PDF | 51 to 89 seconds, average 76 |
| Model cost per memo | $0.14 to $0.21, average $0.17 |
| Figures in the memos traced to their source | 120 of 124 (97%), counting every use; 60 of 62 different figures |
| Figures shown that are right | 60 of 62 (97%) |
| Questions handed to a person | 13 of 75: 8 rightly, 5 where the report had the answer |

**Do not quote the 97% for right figures without this:** with the answer key as first written it was 58 of 62. Every answer marked wrong was checked again and faults were found in the key: three marks went to the system and one went against it. All of this was judged by AI; no person has checked it.

**Traced does not mean right.** Traced means each input is printed on the page named, its quote is there word for word, and the sum is correct. Accenture's debt is traced and still wrong.

## What went wrong

- **Accenture, total debt:** shows $5,149 million, which includes some leases the question left out. About $5,067 million is right. The rating does not change.
- **Wipro, revenue growth:** shows 4.2% from segment revenue, which counts foreign exchange gains. The income statement gives 4.0%. The memo flags it. Its revenue figure is from the same total, but is within the 0.5% allowed, so it counts as right.
- **Two Wipro quotes** were not word for word on the page. The numbers are right, and the memo flags them.
- **Five answers it should have found:** Infosys's debt and debt to equity (the report says "no outstanding borrowings" in words, and the check wants a printed number), DXC's earlier growth and cash flow, and Wipro's goodwill share. In the last three it never found the right page in three searches.

## How it works

1. `reports.py` splits the report at its own page breaks and holds the 15 questions, the same for every company.
2. The tested agent (`agent3`, unchanged) answers each from that report alone.
3. `memo.py` rates four areas by the written thresholds.
4. GPT-6 Luna picks risks with quotes. Plain code checks the quote is there; GPT-6.2 Sol checks it supports the statement.
5. GPT-6.2 Sol writes the words. It cannot type a figure: it writes a name such as `{growth_now}` and the program puts the checked number in. A second call checks the wording.
6. `render_memos.py` makes the PDF, listing every figure's source and what a person should check.

## Versions

| Version | Risks kept | Figures |
| --- | --- | --- |
| First | 4 of 15; three memos had none | as asked once |
| Second (these memos) | 14 of a possible 15 | the same answers, not asked again |

## Run it

`scripts/get_reports.py` first (free: it downloads the five reports, which are not kept here), then `scripts/run_memos.py Infosys` (costs about $0.17), `scripts/score_memos.py`, `scripts/render_memos.py`.

## Limits

- Five large companies in one industry, one report each, one run. The final test's 43% does not describe these memos, and these numbers do not replace it.
- The report's own words only: no news, share price, credit rating or client references.
- Year ends differ by up to seven months. Three companies use US rules and two use international rules. Wipro reports in rupees.
- Accenture's report for the year to August 2026 is newer than the source used.
- Time leaves out getting the report and any human check. The questions were timed in the first run and the writing in the second. How long a person takes to do the same was not measured.
- The text is a converted copy, not the SEC's page. For the three US companies, the main latest-year figures in the answer key were compared with the SEC's tagged data, and they agreed. That was not possible for Infosys and Wipro.

## Sources and terms

The SEC says "EDGAR public filing content are free to access and reuse" ([Webmaster FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions)). Text: [KL3M EDGAR 10-K dataset](https://huggingface.co/datasets/alea-institute/kl3m-data-edgar-10-k), ALEA Institute, CC BY 4.0. Tagged data: [U.S. SEC EDGAR Company Facts](https://huggingface.co/datasets/japan-opendata/us-sec-edgar-company-facts-xbrl), CC0. Links to each original filing are in the memos.
