# Milestone 5: how the self-checking version is built, chosen and scored

Written on 30 December 2026, before any self-checking code had run on a project question.

## The problem this solves
With 200 practice questions, basic RAG gives only 16 wrong answers. Changing the method again and again on those same 200 would flatter the result, and 16 is too few to tell a real gain from luck. The practice wrong answers were also read closely in milestone 4, so ideas for this milestone already come from them.

## Extra development questions
Drawn from the FinQA **train** split, which shares no page with the practice or final questions. Seed 20261231. One question per page, so questions are independent. Only questions whose two dataset answers agree are used, because nobody has reviewed them one by one.

| Set | Questions | Use |
| --- | --- | --- |
| Tuning set | 400 | Try versions of the self-checking step, as often as needed |
| Check set | 600 | Used once, on the version already chosen. Nothing is changed after it is seen |
| Practice set | 200 | The section 4 targets are judged here, with the chosen version, once |

One in five of the tuning and check questions loses its answer page, as in the other sets. Pages holding all the same figures are taken out too.

**Weakness, stated now:** some keys in the new sets will be wrong or vague even though the two dataset answers agree. That adds "wrong" answers no system could avoid, to every version alike. So the rates there are not comparable with the practice set, but the versions can be compared with each other on the same questions.

## Scoring
The same frozen checker and the same measures as `ANSWER_RULES.md`. An answer passed to a person counts as not answered.

- **Main comparison:** wrong answers against basic RAG, question by question, with a 95% range. **Also always shown:** against labels, and against two-way search, the version the self-check is built on.
- **Share of wrong answers caught:** of the first drafts that were wrong, how many were not released as wrong. **False alarms:** of the first drafts that were right, how many were not released as right.

## How the tuning version is chosen
The version with the fewest wrong answers among those that answer at least 85% of answerable tuning questions. (5 points of slack above the 80% target.) If two are within 2 wrong answers, the cheaper one. If none reaches 85%, the one with the highest coverage.

## Go or stop
- **Met:** on the practice set, at least 30% fewer wrong answers than basic RAG and at least 80% coverage.
- **Shown to be real:** on the check set, the 95% range of the change in wrong answers against basic RAG lies wholly below zero.
Both are reported whatever they say. Every version tried is reported.

## Added on 30 December 2026, after the tuning runs and before any system saw the check set
**What the tuning set showed.** Two versions of the self-check were run on it. Reading every answer marked wrong, for the self-check and for two-way search, showed that most were not system mistakes. 78 questions were marked wrong for at least one of the three. For 56 of them the dataset's key is wrong or too vague to score (for example 66.33 where the table says 79, or a missing "million"). Such keys punish the versions that answer more, so they distort the main comparison.

**What changes.**
- **The check set is reviewed first,** blind: no system has run on it. The first 400 of its 600 questions, in the order drawn, are reviewed with the milestone 2 rules (`REVIEW_RULES.md`): keep, correct, or remove for reasons A to E. The other 200 are not used, to keep the reviewing manageable.
- **Tuning choice.** By the rule above, on the raw keys, `agent2` is chosen: 89.4% coverage and 55 wrong. `agent1` had 48 wrong but only 84.1% coverage, under the 85% line.
- **Nothing in `agent2` changes from here on.** Code fingerprints are at the bottom of this file.
- Everything else stays as written, including go or stop.
ce694cf45f282a3e1c8d470809d3d59d3d82abfac641ec567b9ed7e097e547a2  src/ragsearch/agent.py
602836f11b838cd84a2fb881b37c14d8ea370ac1c279012b38301c4e1b02a86d  src/ragsearch/calculator.py
e1ce5421e597e202e488be5acb288b32e8471e37a1f13ac75ec5fa9614bf5d8d  src/ragsearch/searcher.py
51f89881784f0209ca708616f5ed82c1331ddc2d2446f214914d5cf31173ff22  src/ragsearch/answers.py

**Result of the blind review** (done before any run on the check set): 400 reviewed, 36 removed, 47 corrected, 364 kept. Every change and reason is in `check_changes.csv`. Claude did the review; no person has checked it.

## Added after the check and practice runs: one trial of a stronger checker
Written before the trial. Kalash approved one such trial in milestone 3 (GPT-6.2 Sol, about 300 checks, about $8). Sol gets the same instructions and looks once more at every answer `agent2` released on the check set. An answer it objects to would go to a person. **This is exploratory:** the check set has already been seen, so the result can guide the next step but cannot count as proof.
