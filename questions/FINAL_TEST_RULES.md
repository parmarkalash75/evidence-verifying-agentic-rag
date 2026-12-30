# Final test: how the margin of error is worked out

Written on 30 December 2026, before any system had run on a final question. This file does not approve the final test. Kalash approves that separately.

**Decision.** Every 95% range on the final set redraws whole answer pages, each with all its questions. It does not redraw single questions. Kalash left this choice to Claude on 30 December 2026.

**Why.** The 981 final questions share 374 answer pages (1,000 and 377 before the second review on 30 December 2026, which came before any system ran). Questions on one page tend to be right or wrong together, so treating them as 981 separate pieces of evidence would make the range look narrower than it really is.

**How.**
- Code: `page_interval` and `page_relative_change` in `src/ragsearch/evaluate.py`. 5,000 redraws, seed 1.
- The page is the one in `answer_page`. A question whose page was taken out still belongs to that page.
- Two versions are compared on the same questions, with the same pages redrawn for both.
- The change in wrong answers against basic RAG is shown both in points and in percent, each with its range, because the target (30% fewer) is in percent.
- The range is reported whatever it says, including when it takes in no change or less than 30%.

**Known weakness, to be stated with the result.** Only AI has reviewed the final questions. No person has checked them.

## What runs, and what counts as success

Added on 30 December 2026, after Kalash approved the test and before any system ran on a final question.

**Versions, once each, on all 981 questions:** basic RAG, plus labels, plus two-way search, plus reranking, and self-checking (`agent3`: GPT-6 Luna writes and checks, GPT-6.2 Sol checks again). `agent3` is the version frozen in `CONFIRM_RULES.md`. Its prompts, code and models are unchanged. Kalash did not name the version, and was told to say so before the start if the cheaper one was wanted.

**Targets, both on this set:**
1. `agent3` gives at least 30% fewer wrong answers than basic RAG.
2. `agent3` answers at least 80% of the answerable questions.

The gain is called clear only if its 95% range lies wholly below zero. If the range also reaches above -30%, the result says so: the target was met by the measured number, but a smaller true gain is possible.

**Also shown, whatever they say:** the change against labels, two-way search and reranking; the share of given answers that are wrong; correct refusals; source accuracy; wrong first drafts caught; what Luna alone would have released; cost and time per question.

**Failures.** A question that fails because of the network or a rate limit is asked again until it has one answer. A question that has an answer is never asked again. Nothing is scored until every version is complete. No key, question or rule changes after the first call.

**Disclosed.** Claude, while preparing this run, saw the project log's short reasons for the final questions removed in the second review. Those questions are no longer in the set, and `agent3` was already frozen.

**Fingerprints** (first 12 characters of SHA-256):
- `questions/final.csv` 8b1862b7a92c
- `questions/final_hidden_pages.csv` df1228edcca0
- `src/ragsearch/agent.py` 9020728de3ca
- `src/ragsearch/calculator.py` 602836f11b83
- `src/ragsearch/searcher.py` e1ce5421e597
- `src/ragsearch/answers.py` 51f89881784f
- `src/ragsearch/answerer.py` 77915dce1f6d
- `scripts/run_agent.py` e4c958afdeaa
- `scripts/answer_questions.py` f40dff504cd3
- `scripts/score_final.py` e3fc3a304990
