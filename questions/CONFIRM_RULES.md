# Milestone 5, second part: does the stronger checker really help?

Written on 30 December 2026, before the new questions were drawn and before the new agent had run. Kalash approved this test and its cost (about $7).

## The version tested
`agent3` is `agent2` with one more step. When GPT-6 Luna has drafted and checked an answer, GPT-6.2 Sol checks it as well. If Sol objects, the agent searches or drafts again with Sol's reason (still three tries at most), or passes the question to a person. Sol gets the same instructions, plus one line: do not object to which page is cited if the number is the same. Three of its six wrong objections in the first trial were of that kind.

A few tuning questions are run first, only to see that the code works. Then nothing changes.

## The questions
- 600 from the FinQA train split that no system has been scored on, one per page: the 200 left over from the first draw, then new ones with seed 20261232. No page is shared with the tuning, check, practice or final questions.
- One in five loses its answer page, chosen again for the whole set with the same seed.
- **All 600 keys are reviewed before any system runs,** by the rules in `REVIEW_RULES.md`. Nothing is changed or removed afterwards.
- Review result, fixed before any run: 66 removed (2 where the page lacks what is needed, 40 vague or naming no company, 24 contradicting the page), 91 corrected (23 of those only to accept either sign). 534 are left, 429 of them answerable. The review was done by Claude; every change is in `confirm_changes.csv` with its reason.

## Versions run, once each
Basic RAG, plus labels, plus two-way search, and `agent3`. `agent2` is not run again, to save money; each `agent3` record shows what Luna alone would have released on its first try.

## What counts as success
Both must hold on this set:
1. `agent3` gives at least 30% fewer wrong answers than basic RAG, and the 95% range of the change lies wholly below zero.
2. It answers at least 80% of answerable questions.

The change against labels and against two-way search, and the share of given answers that are wrong, are always shown beside it. If either condition fails, that is reported as a failure, and the choice of what to do is Kalash's.

## Frozen
Frozen after 10 tuning questions showed the code works, before any system saw the new questions. Fingerprints (first 12 characters of SHA-256):
- `src/ragsearch/agent.py` 9020728de3ca
- `src/ragsearch/calculator.py` 602836f11b83
- `src/ragsearch/searcher.py` e1ce5421e597
- `src/ragsearch/answers.py` 51f89881784f
- `scripts/run_agent.py` 6159d6354db1
- `questions/confirm.csv` f8f7d3f9dbfd
