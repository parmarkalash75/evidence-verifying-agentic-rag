# Milestone 3: AI model and spending limit

**29 December 2026. Chosen: GPT-6 Luna, with a $40 limit for the whole project.** Costs below are estimates, not measurements. The real cost was far lower per answer: see [ANSWERS.md](ANSWERS.md). Prices were read from the providers' own pages on this date.

## What the project needs

One model writes each answer. One checks it. A third set of calls scores answers with Ragas. The whole-project estimate assumes:

| Work | Calls |
| --- | --- |
| Practice: four simpler versions, 200 questions, three rounds each | 2,400 |
| Practice: self-checking version, 10 rounds, 1.5 tries per question on average, two calls per try | 6,000 |
| Final test: 500 questions, five versions, same average | 3,500 (5,000 if every question uses both extra searches) |
| Ragas scoring | 7,500 smaller calls |

Each main call is taken as 6,000 tokens in (about three report pages plus instructions) and 1,500 out. Pages average about 1,050 tokens on an open model's tokenizer; 50% was added because Claude counts more. The output length is the least certain number, so the range covers 500 to 3,000. Run `scripts/estimate_model_cost.py` to repeat the sums.

## Options

| Option | Price per million tokens, in / out | Estimated project cost (range) | Main drawback |
| --- | --- | --- | --- |
| Claude Haiku 5.5 for everything | $0.10 / $0.50 | $20 ($14 to $29) | Shares a maker with the model that reviewed the answer key |
| GPT-6 Luna for everything | $0.10 / $0.50 | $20 ($14 to $29) | Scored lower than Haiku on two general tests, below |
| Gemini 3.5 Flash-Lite, paid | $0.30 / $2.50 | $82 | Dearer than the two above |
| Low-cost model writes, stronger one checks (Luna with GPT-6.2 Sol, or Haiku with Claude Sonnet 5.6: same prices) | Checker: $2 / $10 | $116 ($75 to $179) | Cost |
| Claude Sonnet 5.6 for everything | $2 / $10 | $404 | Cost |
| Gemini 3.5 Flash-Lite, free tier | $0 | $0 | Users report 500 requests a day, so 11,900 main calls take about 24 days; Google may use the content to improve its products |
| Open model on this computer | $0 | $0 | No graphics card. Rough guess, not measured: minutes per answer, so weeks in all |

*(As it turned out, Ragas was not used: the exact-number checker did the scoring.)* Ragas scoring uses the same model as the row, except that the "stronger one checks" row uses the low-cost model.

## Recommendation

GPT-6 Luna (OpenAI) for writing, checking and scoring, with a $40 limit for the whole project. That includes one practice trial of a stronger checker, GPT-6.2 Sol (300 checks, about $8 at $2 / $10), because a checker that is the same model as the writer may repeat its mistakes. Using Sol beyond that trial was a separate decision.

Claude Haiku 5.5 costs the same. Luna is preferred for **independence:** a Claude model reviewed and corrected the answer key for the test questions. If a Claude model also wrote the answers, both could share the same blind spots and the score could look better than it is. A practical reason also counted: a Claude key might not have worked in the workspace used for the build.

**What this gives up:** on two knowledge-work tests published by Anthropic, Haiku 5.5 scored higher than Luna (1620 against 1437, and 1578 against 1336). Neither tests finance questions. The model name will be one setting in the code, so it can be swapped.

## Sources

- Claude: https://platform.claude.com/docs/en/about-claude/pricing
- OpenAI: https://developers.openai.com/api/docs/pricing.md
- GPT-6 Luna: https://developers.openai.com/api/docs/models/gpt-6-luna
- Google: https://ai.google.dev/gemini-api/docs/pricing
- Google free limits, reported by a user: https://discuss.ai.google.dev/t/free-tier-daily-quota-not-reset-at-midnight-pacific-on-2-nov-2026-429-limit-500-after-one-request-gemini-3-5-flash-lite/197849
- Haiku scores: https://www.anthropic.com/claude-haiku-5-5
