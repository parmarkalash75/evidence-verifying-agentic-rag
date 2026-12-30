# Search: finding the right page (milestone 1)

**29 December 2026. Measured on all 883 practice questions, searching 2,789 pages. No test question was opened, searched with or scored. No AI answers are involved yet.**

Scores are the share of questions whose right page was in the top three results.

## The pilot is reproduced

| Method | Pilot report | Repeat | Rebuilt in Qdrant |
| --- | --- | --- | --- |
| Basic search by meaning | 58% | 58.0% | 58.0% |
| Search by meaning, with labels | 86% | 85.7% | 85.7% |
| Labels plus two-way search | 90% | 90.1% | 91.4% |
| Word search only, with labels | 87% | 87.3% | 92.3% |

The rebuilt passages are word for word the same as the pilot's.

**Why Qdrant's word search scores higher.** The pilot's library gives very common words too much weight: "the" is in 96% of passages and still got a weight of 2.02. Qdrant gives it 0.04. Changing only that rule in a hand-built word search moved the score from 87.3% to 92.3%, which is the whole gap.

## Every version tried

Ranges are 95% margins of error. "Stock words" is Qdrant's ready-made word search, which ignores common words and trims word endings. "Our words" is the pilot's way of splitting text into words.

| Version | Top 1 | Top 3 | Top-3 range | Gain over basic |
| --- | --- | --- | --- | --- |
| No labels: meaning | 33.4% | 58.0% | 54.8 to 61.2 | +0.0 (+0.0 to +0.0) |
| No labels: words only (ours) | 57.8% | 80.5% | 77.8 to 83.1 | +22.5 (+19.3 to +25.8) |
| No labels: two-way (our words) | 48.1% | 71.3% | 68.4 to 74.3 | +13.4 (+10.9 to +16.0) |
| No labels: words only (stock) | 57.5% | 79.2% | 76.4 to 81.9 | +21.2 (+17.8 to +24.6) |
| No labels: two-way (stock words) | 46.1% | 70.4% | 67.4 to 73.5 | +12.5 (+10.0 to +15.1) |
| Labels: meaning | 58.2% | 85.7% | 83.4 to 88.0 | +27.7 (+24.7 to +30.9) |
| Labels: words only (ours) | 69.8% | 92.3% | 90.4 to 94.0 | +34.3 (+31.1 to +37.5) |
| Labels: two-way (our words) | 68.0% | 91.4% | 89.6 to 93.2 | +33.4 (+30.2 to +36.6) |
| Labels: words only (stock) | 77.0% | 94.1% | 92.5 to 95.6 | +36.1 (+32.8 to +39.4) |
| Labels: two-way (stock words) | 69.1% | 92.3% | 90.5 to 94.0 | +34.3 (+31.1 to +37.5) |
| Labels, tables whole: meaning | 65.5% | 89.5% | 87.4 to 91.4 | +31.5 (+28.3 to +34.7) |
| Labels, tables whole: words only (ours) | 75.7% | 93.5% | 91.8 to 95.1 | +35.6 (+32.4 to +38.8) |
| Labels, tables whole: two-way (our words) | 73.0% | 93.9% | 92.2 to 95.4 | +35.9 (+32.7 to +39.1) |
| Labels, tables whole: words only (stock) | 76.4% | 95.1% | 93.7 to 96.5 | +37.1 (+33.9 to +40.4) |
| Labels, tables whole: two-way (stock words) | 75.4% | 95.4% | 93.9 to 96.7 | +37.4 (+34.2 to +40.4) |

## What this shows

- **Labels give most of the gain:** 27.7 points for search by meaning (range 24.7 to 30.9).
- **Keeping tables whole helps two-way search:** 2.5 points with our words (0.8 to 4.3) and 3.1 with stock words (1.5 to 4.6). For word search alone, the top-3 change is too small to be sure of.
- **Two-way search has not beaten word search alone on this data.** With labels and the pilot's passages, word search was 0.9 points ahead with our words (range -1.0 to 2.8) and 1.8 ahead with stock words (0.0 to 3.7). With whole tables they are level: 95.4% against 95.1%.

## Limits

- **The questions are easy to look up.** 81% name both the company and the report year (a rough word match), and they were written from the pages, so they share words with them. This favours labels and word search. Real questions will be vaguer.
- **The labels came ready-made** with the dataset. Real reports would need them worked out.
- **Fifteen versions were scored on the same 883 questions,** so the best one is probably slightly flattered. The final test will use other questions.
- **Whole-table passages changed two things at once:** tables stay together, and each gets the 40 words before it. Tables over the size limit are still split between rows.
- **Scores can move slightly between runs.** Two runs differed by up to 0.2 points in the top three and 0.9 in the top one. The likely cause is how Qdrant orders tied results; this was not tested.

## Larger check: 6,251 more practice questions

Added on 29 December 2026, to check the results on more questions. These are the train questions, on 2,110 pages. No version was chosen using them. Ranges resample whole pages, because several questions share a page. All 15 versions are in `results/train_6251.csv`.

| Comparison, top 3 | 883 questions | 6,251 questions |
| --- | --- | --- |
| Labels, search by meaning, against no labels | +27.7 (24.7 to 30.9) | +24.9 (23.4 to 26.5) |
| Word search against two-way, labels, our words | +0.9 (-1.0 to 2.8) | +0.2 (-0.6 to 1.0) |
| Word search against two-way, labels, stock words | +1.8 (0.0 to 3.7) | +1.8 (1.1 to 2.6) |
| Tables whole, two-way, our words | +2.5 (0.8 to 4.3) | +1.8 (1.0 to 2.5) |
| Tables whole, two-way, stock words | +3.1 (1.5 to 4.6) | +1.8 (1.0 to 2.5) |

With tables whole, word search and two-way search are still too close to call: -0.6 (-1.3 to 0.0) with our words and +0.4 (-0.3 to 1.1) with stock words.
