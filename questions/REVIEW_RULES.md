# Question sets: how they are drawn and reviewed

Written on 29 December 2026, before any practice or final question was drawn. No answering system existed.

## Draw
- Source: T2-RAGBench, FinQA part only. Practice comes from the dev split, final from the test split.
- Seeds: practice 20261228, final 20261229.
- Questions are sorted by id, shuffled with the seed, and reviewed in that order. Reviewing stops at 200 (practice) or 500 (final) kept questions. A removed question is replaced by the next one in the order.

## Review: three possible outcomes
1. **Keep.** The page supports the reference answer.
2. **Correct.** The question is sound but the reference answer is wrong, or its scale, sign or type is. The corrected value must follow from the page, and the reason is published.
3. **Remove**, only for one of these reasons:
   - A: the page does not hold what is needed to answer.
   - B: the wording has two or more fair readings with different answers.
   - C: the question contradicts the page, so no answer is right.
   - D: it repeats a question already kept (same page, same answer).
   - E: the answer is not one number or a yes/no.

A question is never removed for being hard, or because a system got it wrong.

## Questions with the answer page removed
- One in five: 40 practice, 100 final. Whole pages are picked at random with the same seed until the number is reached exactly, so no answerable question loses its page.
- If another page holds all the figures needed, that page is removed too. If an answerable question depends on it, a different page is picked.

## Who reviews
Claude (AI) reviews every question against the evidence marked in the original FinQA dataset, opening the page when something looks off. Kalash checks a sample of practice questions by hand.

## Checker frozen before the final questions were opened
`src/ragsearch/answers.py`, SHA-256 `51f89881784f0209ca708616f5ed82c1331ddc2d2446f214914d5cf31173ff22`, frozen on 29 December 2026. Any later change has to be logged with its reason.

## Rule added after Kalash's hand check, 29 December 2026
When a question compares one named thing with another ("A compared to B"), the difference is A minus B. If A is ahead, a minus sign is wrong. If A is behind, the plain size without a sign is still accepted. This changed 2 practice and 4 final questions before any system had run.

## Growing the final set, 30 December 2026

Written after Kalash approved growing the final set from 500 to about 1,000, and before any of the new questions was read. No system had run on any final question.

- **Order:** the same shuffled order (seed 20261229, `final_order.csv`), carried on from where the first review stopped. The first review ended at question 564 in that order; the 582 after it are new. Nothing is skipped or picked by hand.
- **Size:** reviewing stops at 1,000 kept questions. If the test split runs out first, every question that passed is used, and that is the final size.
- **Review:** the same three outcomes and the same five reasons for removal. A new question is also compared with the 500 already kept for repeats.
- **Pages taken out:** one in five again. They are drawn afresh for the whole larger set, by the same code and seed, so every question has the same chance. Keeping the old choice would break when a new question depends on a page already taken out, or on a copy of one. The first choice is kept in `questions/first_500/`.
- **First 500:** their decisions are not reopened. If a new question shows that one is faulty, it is logged with the reason.
- **Not known to the reviewer:** how any system would answer a final question. None has been run, and none may be.

## Second blind review, 30 December 2026

Written before the second review began. No system had run on any final question.

- **What:** all 1,000 kept final questions are checked again against their pages, by Claude in a separate thread that did not read any system's answers or results to single questions. It knew the overall totals from milestones 4 and 5.
- **Same rules:** the same three outcomes and the same five reasons for removal. Nothing else is a reason.
- **One change:** the first 500 are now reopened too. The earlier line "their decisions are not reopened" no longer holds.
- **Size:** the test split is used up, so a removed question is not replaced. One in five questions still loses its answer page, drawn by the same code and seed.
- **Before-state:** kept in `questions/before_second_review_2026-12-30/`.
- **Outcome:** 981 kept, 19 removed, 3 answers corrected. One in five of 981 is not a whole number, so 196 lose their page, the nearest count.
