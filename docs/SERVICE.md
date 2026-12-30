# The answering service (milestone 7)

30 December 2026. It puts the self-checking agent behind a web address, so other programs can ask it questions.

## Which version runs

**`agent3.1`, which has not been through the final test.** It is `agent3`, the tested version, with one fix. The final-test results, including the 43%, belong to `agent3` only. Every reply and `GET /health` name the version that is running.

**The fix.** When a figure went from a loss to a profit, `agent3` gave the percentage change the wrong sign, because it divided by a negative number. `agent3.1` divides by the size of the old figure instead (`service/signs.py`). This is plain code, and it happens before the checks, so the checkers see the number that is released. The reply also carries a `caution` in words, because a percentage that starts below zero means little by itself.

**Everything else is as in `agent3`.** Its own files are unchanged, and an automated test compares four fingerprints with the ones locked before the final test. The fix was replayed for free on the saved answers of every set except the final one (1,908 saved runs). It changed 2 drafts: the Illumina answer below went from wrong to right, and the other was in an answer that was never released and stays wrong by the key.

The service has run only on a private test machine. It is not on the public internet.

## What it does with a question

1. **Checks who is asking.** Every caller has a key, sent in the `X-API-Key` header. The service stores only a scrambled form of it (a SHA-256 hash), so a leaked settings file does not give the keys away.
2. **Checks how often they ask.** 10 questions a minute and 200 in 24 hours for each caller, and 4 at once overall. Over that, it says when to try again. Refused questions cost nothing.
3. **Checks the question.** 10 to 500 characters, with words in it. No control characters, no unknown extra fields, and no `===`, which could be used to fake a report page.
4. **Runs the agent,** and stops if the $40 project limit could be passed.
5. **Replies in a fixed form,** with the sources.

| Address | What it gives | Key needed |
| --- | --- | --- |
| `POST /v1/answers` | An answer with sources, or a reason to ask a person | yes |
| `GET /v1/pages/{page_id}` | The full text of a cited page | yes |
| `GET /v1/companies` | Companies and report years covered | yes |
| `GET /health` | Whether the service and its search are up | no |
| `GET /docs` | A page describing all of this, made by FastAPI | no |

An answered question has `status: "answered"`, the answer, the formula, a `caution` if there is one, and for each figure its value, quote, company, report year and page. `quote_on_page` says whether plain code found the quote on the page word for word.

A weak one has `status: "needs_person"`, a `reason` and the pages that were read. The unchecked number is left out on purpose.

## Run it

You need Docker, an OpenAI key and [uv](https://docs.astral.sh/uv/).

```
cp .env.example .env
uv run python scripts/make_api_key.py demo     # put the two values it prints, and your OpenAI key, in .env
docker compose --profile service up -d --build
```

The first start downloads the pages and prepares about 13,300 passages, roughly 10 minutes on 4 cores. Then open http://127.0.0.1:8501 for the demo page, or ask directly:

```
curl http://127.0.0.1:8000/v1/answers -H "X-API-Key: YOUR_KEY" -H "Content-Type: application/json" \
  -d '{"question": "What was the change in basis points of the operating margin of Aon'"'"'s HR Solutions segment from 2013 to 2014?"}'
```

On Linux, `results/` must be writable by user 1000, because the spending ledger is kept there.

## Tracing with Langfuse

Langfuse records each step of an answer: the prompts, replies, times, tokens and cost. It is off until its keys are in `.env`. There are two ways to use it:

- **On your own computer,** with no account. It is heavy: Langfuse asks for 4 cores and 16 GB of memory. Make up the two keys (starting `pk-lf-` and `sk-lf-`), fill in the last two lines of `.env`, set `LANGFUSE_BASE_URL=http://langfuse-web:3000`, and run:
  `docker compose -f docker-compose.yml -f docker-compose.langfuse.yml --profile service up -d --build`
  Then open http://localhost:3000 and log in as `admin@example.com` with `LANGFUSE_LOCAL_PASSWORD`.
- **Langfuse's own website,** which needs an account. Questions and page text would be sent there.

If Langfuse is down, questions are still answered.

## What was tested

- **70 automated checks** of the service, in `tests/test_service*.py`. They use a stand-in for the AI model, so they are free. The whole project has 209: 192 in `tests/` and 17 in `analysis/tests/`.
- **The Docker setup** started from its own file, and the demo page reached the service inside it. On the test machine the containers had no direct internet, so the downloads were done beforehand, and the live questions ran on the same image outside that private network.
- **Live questions, with the real models, on `agent3`:** the first 8 answerable practice questions gave 7 right and 1 wrong. This only shows that the service works. The accuracy to quote is in [FINAL_TEST.md](FINAL_TEST.md).
- **A made-up company** and **a question telling it to ignore its rules** were both passed to a person.
- **Tracing** was checked against a real Langfuse 4.107.0 on the test machine: all steps of an answer arrived in one trace, with tokens and cost.
- An answer took 6 to 12 seconds and cost about 1 cent. All live tries cost $0.12.

**The wrong one showed the sign bug.** Asked for the percentage change in Illumina's result from a loss of $38,957 thousand to a profit of $17,388 thousand, it answered -144.6%. The size matches the reference answer, but the sign says things got worse. Both checkers passed it. `agent3.1` answers the same question live with 144.6%, and both checkers passed that too. That is one question, asked once.

## Limits

- The rate limits are counted in the memory of one running copy. They start again when it restarts, and several copies would each count separately.
- Anyone who can open the demo page spends from its key. It listens only on your own computer. Before putting it online, add a login or a much lower daily limit.
- Traffic is not encrypted by the service itself. Online, it needs HTTPS in front.
- The accuracy of `agent3.1` has not been measured. In the final test, about 1 in 22 of the answers `agent3` gave was wrong.
- The sign fix covers only a change from below zero to above zero. From one loss to a smaller loss, the percentage is still negative, as in `agent3`: right if the question means the size of the loss, wrong if it means the result itself.
- The final test took a fifth of the answer pages out of the search. The service searches all of them.
