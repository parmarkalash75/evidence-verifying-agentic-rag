# Milestone 4: how basic RAG is run and scored

Written on 30 December 2026, before any AI answer to a project question existed.

## What is run
Each version finds three report pages and gives them to GPT-6 Luna, with the same instructions and settings. One call, no checking, no second try. The instructions let the model say "I don't know", as ordinary RAG instructions do, so the baseline is not made weak on purpose.

| Version | Pages come from |
| --- | --- |
| Basic RAG (the baseline) | search by meaning, no labels |
| Plus labels | the same, with company and year on every passage; the model sees the labels too |
| Plus two-way search | labels, search by meaning and by words, combined |
| Plus reranking | the same, with the top 30 passages reordered by the pilot's reranker |
| Right page given (not a version) | the right page only, for the 160 answerable questions; shows what is lost even when search is perfect |

Passages are the pilot's 200 words with a 40-word overlap. Pages taken out of the practice set are not in the search at all.

## How it is scored
The frozen checker (`answers.py`) decides right, wrong, refused or unreadable. Then:
- **Wrong-answer rate (the headline):** answers given that are wrong or unreadable, out of all 200 questions.
- **Coverage:** answerable questions that got any answer, out of 160. **Right answers:** out of 160.
- **Correct refusals:** out of the 40 questions whose page was taken out.
- If a taken-out question still gets the right number, it is counted separately, not as wrong and not as a correct refusal.
- **Source accuracy:** of answers given to answerable questions, how many name the right page.
- Every rate has a 95% range from resampling questions. Two versions are compared question by question.

A checker verdict that looks unfair is reported, not changed by hand. Every version run is reported.
