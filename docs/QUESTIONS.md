# Milestone 2: question sets and number checker

29 December 2026; final set grown from 500 to 1,000 on 30 December 2026, then cut to 981 by a second review the same day. All questions come from FinQA, the first part of T2-RAGBench. No answering system had run on any of them when this was written; the final set was used once, later, in [FINAL_TEST.md](FINAL_TEST.md).

## What exists

| | Practice | Final | Final before the second review |
| --- | --- | --- | --- |
| Drawn from | dev split, seed 20261228 | test split, seed 20261229 | same |
| Questions reviewed | 220 | 1,147 (the whole test split) | 1,147 |
| Removed | 20 | 166 | 147 |
| **Kept** | **200** | **981** | 1,000 |
| Answer page left in | 160 | 785 | 800 |
| Answer page taken out | 40 | 196 | 200 |
| Dataset's stored answer wrong (kept questions) | 25 | 118 | 121 |
| Dataset's typed answer wrong or missing | 33 | 133 | 134 |
| Both wrong | 16 | 83 | 83 |

Why questions were removed:

| Reason | Practice | Final | Final before the second review |
| --- | --- | --- | --- |
| The page lacks what is needed | 3 | 23 | 19 |
| Two or more fair readings | 8 | 58 | 45 |
| The question contradicts the page | 4 | 33 | 31 |
| Repeats a kept question | 4 | 47 | 47 |
| Not one number or a yes/no | 1 | 5 | 5 |

**Second review, 30 December 2026.** All 1,000 final questions were checked again before any system ran on them: 19 removed, 3 answers corrected, 978 left as they were. The reasons are in [DECISIONS.md](DECISIONS.md). The earlier version is in `questions/before_second_review_2026-12-30/`.

Every removal and correction, with its reason, is in `questions/practice_changes.csv` and `questions/final_changes.csv`. The rules were written before the draw: `questions/REVIEW_RULES.md`.

About one kept final question in twelve (83 of 981) had no correct answer in the dataset at all. A system scored on the raw dataset would be marked wrong for being right on those.

## How the checker decides

It is plain code with no AI (`src/ragsearch/answers.py`).

- **Right:** within 1% of the reference, or the reference honestly rounded to at least two digits.
- **Wrong:** a different number, the wrong direction, or the wrong size (thousands for millions). The reason is reported.
- **Refused:** the answer says it does not know. **Unreadable:** no single number was given, so listing several cannot win.

Why 1%: on 7,134 dev and train questions, 0.35% of the other numbers printed on the same page would be wrongly accepted at 1%, against 0.20% at 0.1% and 0.51% at 2%.

The paper's own looser rule ignores direction and size. It is kept as `paper_match`, only for comparing with published scores.

## Limits

- **One reviewer of the whole set, and it was AI.** A person checked 20 practice questions by hand, drawn with seed 20261230: 12 left as they were and 8 with a corrected dataset answer. That person agreed with all 20 answers, two of them after an explanation, and found one unfair checker result, which led to six fixes in the answer key (`questions/hand_check_results.csv`). No person has checked the final set.
- **The 981 questions share 374 pages.** Questions on one page tend to be right or wrong together, so 981 questions tell us less than 981 separate ones would. The final margin of error redraws whole pages, not single questions (`questions/FINAL_TEST_RULES.md`).
- **The test split is used up.** No more final questions can be added from FinQA.
- **Both reviews were by AI.** The second reviewer had not seen how any system answered a question, but knew the overall results of milestones 4 and 5, and that faulty keys and vague questions had caused many "wrong" marks on other sets. The same kind of AI can also miss the same mistake twice.
- **The reviewing AI has seen the final questions.** They must not be used to choose or adjust anything. The checker was frozen first, and its fingerprint is in the rules.
- **The review followed the evidence marked in FinQA,** opening the full page when something looked off. A mistake that looked consistent could have been missed.
- **Pages taken out:** other pages holding the same figures were also removed. A search for rounded or rescaled copies (`scripts/find_other_answer_pages.py` since 30 December) found six more in all, listed in `questions/*_other_answer_pages.csv`. A page giving the answer in some other way could remain. A few removed pages only share small numbers by chance.
- **Practice's one in five without an answer** was chosen to mirror the final set.
- Four tests that need the Qdrant database were skipped, because it was not running. The search code was not changed.
