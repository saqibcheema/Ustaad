# 003 — Nebius fast-model benchmark

| | |
|---|---|
| Step | 003 |
| Title | Nebius fast-model benchmark (live tutor LLM, plus a first look at deep models) |
| Date | 2026-12-17 |
| Phase | Phase 0 (setup and spikes) in [PLAN.md](../../PLAN.md) |
| Status | **Approved by the user 2026-12-17** (see the update at the end) |
| Product code changed | None. Only spike code under `backend/spikes/llm/` and tests |

This report follows [DOCUMENTATION_STANDARD.md](../DOCUMENTATION_STANDARD.md). The scope comes from [report 000](000-project-discovery.md) (roadmap row 003 and Amendment 1). The previous step is [002](002-cloud-stt-spike.md). Measured numbers and the final choice are also recorded in [docs/DECISIONS.md](../DECISIONS.md).

---

## 1. Step overview

**Goal.** Choose the language model that will answer the user's spoken doubts during the live call (the "fast model"), using measurements instead of guesses: how soon the first spoken words arrive, how fast the text streams, how good the answer is for a tutor that speaks English with a light Roman Urdu touch, and what one answer costs. A first look at "deep" models (for hard why/how questions and later background research) was added.

**Scope that actually ran**

- 25 questions in [`backend/spikes/llm/questions.jsonl`](../../backend/spikes/llm/questions.jsonl): 20 "doubts" (8 in English, 12 in a Roman Urdu and English mix) and 5 hard questions. Each has a short synthetic book excerpt, the question, and what a good answer must cover and must avoid.
- 5 fast candidates and 3 deep candidates on Nebius Token Factory.
- A judge model that scores anonymous answers.

**Prerequisites.** Step 001 (uv project) and Step 002 (the spike layout and the habit of caching results). The user added `NEBIUS_API_KEY` to the git-ignored `backend/.env` and approved a plan with a **hard cap of $1.00** of Nebius credits before any paid call.

**Who did what.** The question set and the first version of the benchmark script were written by a Sonnet subagent (medium effort), following the project rule that moderate tasks go to Sonnet. The review, fixes, real runs and analysis were done by the lead session (Opus), because money safety and analysis are the hard parts.

**Acceptance criteria** (roadmap row 003) and how they ended up:

| Criterion | Result |
|---|---|
| Latency measured per candidate | Met: first token and first spoken text, median and p90, plus tokens per second (section 7.2) |
| Answer quality measured per candidate | Met, with limits: LLM judge on 20 doubts plus the lead's own reading of 5 doubts (section 7.3, 7.6) |
| Cost per answer measured per candidate | Met, from the usage numbers Nebius reports |
| Spending stayed under the approved cap | Met: about $0.32 against a $1.00 cap (section 7.2) |
| Fast-model choice and a fallback recorded | Met: proposed in section 3, recorded in `docs/DECISIONS.md`, needs your approval |

---

## 2. What was built

1. **Model lister:** [`backend/spikes/llm/list_models.py`](../../backend/spikes/llm/list_models.py). One free, read-only call to `GET /v1/models?verbose=true`. It prints each model's id, context length and price per million tokens and saves the raw list to the git-ignored `backend/spikes/outputs/llm/models.json`. This gave exact model ids and prices for the plan instead of guessed ones.
2. **Pure helpers:** [`backend/spikes/llm/common.py`](../../backend/spikes/llm/common.py). The tutor and judge prompts, price math, the streaming-chunk accumulator, the judge-reply parser, the answer anonymiser and the statistics. No network and no files, so everything is unit tested.
3. **The benchmark runner:** [`backend/spikes/llm/nebius_bench.py`](../../backend/spikes/llm/nebius_bench.py). It plans requests, prints a worst-case cost plan, streams answers from Nebius, enforces the spending cap, caches results, runs the judge and writes `summary.md`.
4. **The question set:** [`backend/spikes/llm/questions.jsonl`](../../backend/spikes/llm/questions.jsonl), 25 rows, plus an empty [`backend/spikes/llm/__init__.py`](../../backend/spikes/llm/__init__.py).
5. **Tests:** [`backend/tests/test_llm_spike.py`](../../backend/tests/test_llm_spike.py), 30 new tests.

**What the product can do after this step:** still nothing user-facing. The project now knows which fast LLM to put in the voice loop, how to configure it (thinking off), and has a repeatable benchmark (section 9).

**Deliberately not included**

- Any LLM code inside the product package `backend/src/ustaad/`. The voice loop is Step 005.
- Voices and TTS (Steps 004 and 005). The "spoken style" score here judges the text only, not how it sounds.
- Real book content. The excerpts are short synthetic passages written for the test.
- A final deep-model choice. Five hard questions are too few; it can be revisited in Phase 4 (deep research).

---

## 3. Why it was built

**The problem.** In a voice call the user hears the first words of an answer only after the model starts sending text. If the fast model is slow, thinks silently for seconds, or answers with markdown and bullet lists that a text-to-speech voice would read aloud badly, the tutor feels broken. The model also runs on every interruption, so cost per answer matters on a zero budget.

**Why now.** Step 005 (the voice loop) needs a chosen LLM. Step 004 (the voice ear test) does not depend on this step.

**Why this approach.** Measure on tutor-style questions, with the real system prompt, from this laptop, with streaming (which is how the live call will use the model). Use an LLM judge for quality because there are 300 answers and one person cannot grade them all, then check the judge by reading a sample by hand.

### Candidates and prices

Prices are USD per million tokens (input / output), read from the free `GET /v1/models?verbose=true` call. `Qwen3.8-27B` was dropped from the fast list because its output price is $3.00 per million. `nvidia/Nemotron-3_5-Lightning` was added after it showed up in the list as the cheapest model.

| Role | Model id | In / out $ per M |
|---|---|---|
| Fast | `Qwen/Qwen3-30B-A3B-Instruct-2507` | 0.10 / 0.30 |
| Fast | `openai/gpt-oss-120b` | 0.15 / 0.60 |
| Fast | `zai-org/GLM-5.3-Flash` | 0.15 / 0.50 |
| Fast | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 0.30 / 1.20 |
| Fast | `nvidia/Nemotron-3_5-Lightning` | 0.06 / 0.24 |
| Deep | `deepseek-ai/DeepSeek-V4-Pro-0813` | 1.32 / 3.96 |
| Deep | `moonshotai/Kimi-K3` | 3.00 / 15.00 |
| Deep | `zai-org/GLM-5.4` | 1.40 / 4.40 |
| Judge | `deepseek-ai/DeepSeek-V4-Pro-0813` | 1.32 / 3.96 |

### Decision (proposed; you approve)

- **Live fast model: `deepseek-ai/DeepSeek-V4.1-Flash-1017` with `reasoning_effort: "none"`.** Best quality by the judge (overall 4.83) and by the lead's own reading, first spoken text at a median of 0.67 s, and about $0.00026 per answer (roughly $0.26 per 1000 answers).
- **Fallback: `openai/gpt-oss-120b` with `reasoning_effort: "low"`.** Fast (216 tokens per second), cheaper per answer ($0.00016), but it sometimes writes markdown (strip it before TTS) and gives longer answers.
- **Not chosen:**
  - `zai-org/GLM-5.3-Flash`: thinking could not be switched off on Nebius, so the first spoken word arrives at a median of 3.33 s.
  - `Qwen/Qwen3-30B-A3B-Instruct-2507` and `nvidia/Nemotron-3_5-Lightning`: cheapest and fast, but lower quality plus style or grounding problems (section 7.3). Nemotron stays a candidate for very cheap simple tasks later.
- **Deep model: tentative `deepseek-ai/DeepSeek-V4-Pro-0813`.** With only 5 questions there is no clear winner on quality (4.72, 4.80 and 4.76 are within noise), but it is the cheapest per answer ($0.0018 against $0.0078 for Kimi-K3 and $0.0040 for GLM-5.4). First spoken text with thinking arrives at 1.7 to 2.9 s, which is fine because deep research runs in the background. The final deep choice can be revisited when Phase 4 is built.

---

## 4. How it works

### 4.1 Finding models and prices (`list_models.py`)

`main()` loads the key from `backend/.env`, calls `GET /v1/models?verbose=true`, writes the raw JSON, and prints a Markdown table. `per_million()` converts Nebius's price per single token (a string such as `"0.00000003"`) into dollars per million tokens. The key is never printed. This call uses no tokens and costs nothing.

### 4.2 Planning without spending (`nebius_bench.py`)

```text
python -m spikes.llm.nebius_bench                 -> prints the plan, sends nothing
python -m spikes.llm.nebius_bench --dry-run       -> runs everything with a fake streamer
python -m spikes.llm.nebius_bench --confirm-paid  -> real, paid run (needs NEBIUS_API_KEY)
```

Without `--confirm-paid` the program only prints a **plan**: for each phase, how many requests exist, how many are not yet cached, and the **worst-case** cost (every request assumed to use all its allowed output tokens). Nothing is sent and no key is needed. The benchmark has four phases:

| Phase | What it sends | Max output tokens |
|---|---|---|
| `smoke` | 1 question (d01) to every model, to see whether each model streams reasoning | 200 |
| `fast` | 20 doubts, 5 fast models, 3 repeats each (300 requests) | 800 |
| `deep` | 5 hard questions, 3 deep models (15 requests) | 4000 |
| `judge` | 1 request per question, scoring all models' anonymous answers (25 requests) | 800 |

### 4.3 One request, start to finish

1. `generation_groups()` builds one list of `Job` objects per model. A `Job` carries the model, messages, token cap, price and any extra body fields (`EXTRA_BODY`).
2. `run_phase()` starts all the model groups at the same time with `asyncio.gather`, but inside one group requests run one after another (details in 5.9).
3. For each job, `run_group()` skips it if it is already in the cache, then **reserves** its worst-case cost from the `Budget`. If the budget would be exceeded, that job and all later ones are skipped.
4. `send_with_retries()` calls the streamer. `NebiusStreamer` posts to `/chat/completions` with `"stream": true` and `stream_options.include_usage`, reads the reply line by line, and `parse_sse_line()` turns each line into a chunk. `StreamAccumulator.feed()` records the text, the reasoning text, the time of the first token and of the first spoken text, and the final usage numbers.
5. The real cost is computed from the reported token counts (`cost_usd()`), the budget is **settled** (reservation replaced by the real cost), and one line is appended to `results.jsonl`.
6. A failed request is printed, **not cached** (so a re-run retries it), and charged its worst case against the budget.
7. For judge jobs, `build_record()` also parses the judge's JSON with `parse_judge()`. A bad reply raises `ValueError`, which makes it an error and keeps it out of the cache.
8. At the end `build_summary()` joins the cache into `summary.md`: fast table, deep table, judge tables, the smoke table, two sets of sample answers and the run totals.

### 4.4 The judge flow

For each question, `judge_jobs()` collects the cached answers of all models (repeat 0 only), calls `anonymize()` to shuffle them and label them A, B, C and so on, and builds one prompt containing the excerpt, the question, `must_cover` and `must_avoid` lists, and the labelled answers. The judge must reply with JSON only: for each label, five scores from 1 to 5 (`CRITERIA`: correctness, grounded in the excerpt, covers the must-cover points, spoken style, language fit). The labels are mapped back to model names afterwards. A question whose answers are not all cached yet is skipped.

### 4.5 What was run, in order

1. `list_models.py` (free).
2. Smoke: 8 requests, $0.008.
3. A thinking-off probe (a scratch script that is not in the repository): 8 requests, about $0.0016.
4. Fast: 300 requests, $0.051, 0 errors.
5. Deep: 15 requests, $0.068, 0 errors.
6. Judge, first attempt: **all 25 requests failed** (section 7.4).
7. Judge, second attempt after the fix: 25 requests, $0.066, 0 errors, run with `--max-usd 0.87` to leave room for spending that the cache does not record.

---

## 5. Technical learning breakdown

### 5.1 OpenAI-compatible APIs

**Plain language.** Many LLM hosts copy the same web interface that OpenAI made popular, so one piece of client code can talk to many of them.

**Precisely.** Nebius Token Factory serves `POST https://api.tokenfactory.nebius.com/v1/chat/completions` with a JSON body `{"model", "messages": [{"role", "content"}], "max_tokens", "temperature", "stream"}` and an `Authorization: Bearer <key>` header. `GET /v1/models` lists models. Because the format is the same, the spike uses plain `httpx` (see `NebiusStreamer`) and no vendor SDK, and the product can later swap hosts by changing `BASE_URL`, the key and the model id. Model-specific extras (like `reasoning_effort`) are added to the same body (`EXTRA_BODY`, `build_body()`).

### 5.2 Streaming with Server-Sent Events (SSE) and `stream_options.include_usage`

**Plain language.** Without streaming, the server thinks, writes the whole answer, then sends it, so you wait for everything. With streaming it sends the answer in small pieces as they are produced, so you can start speaking after the first sentence.

**Precisely.** With `"stream": true` the reply is a long-lived HTTP response in the Server-Sent Events format. Each event is a line like `data: {json}`; the last is `data: [DONE]`; lines starting with `:` are keep-alive comments. `parse_sse_line()` handles exactly these cases and returns `None` for blank, comment or unparsable lines. Every JSON chunk has `choices[0].delta` with a piece of text in `content` (or `reasoning_content`, see 5.4) and a `finish_reason` at the end. Streamed replies do not report token usage unless you ask, so the body sets `"stream_options": {"include_usage": true}`: the last chunk then has an empty `choices` list and a `usage` object with `prompt_tokens` and `completion_tokens`. Those are the numbers used for the cost. If usage is missing, `StreamAccumulator.finish()` falls back to an estimate (4 characters per token) and marks `usage_estimated`.

### 5.3 TTFT versus first spoken content, and why it matters for voice

- **Time to first token (TTFT)** is the time from sending the request until the first piece of anything arrives. `first_token_s` in the code counts either spoken text or reasoning text.
- **Time to first content** (`first_content_s`) is the time until the first piece of *spoken text* arrives. This is what the text-to-speech engine waits for.

For a voice product the second number is the one that matters, because reasoning text is never spoken. A model can show a TTFT of 0.8 s but start speaking only at 3.3 s because it was thinking silently. This is exactly what happened with GLM-5.3-Flash (TTFT median 0.81 s, first content median 3.33 s). Both are measured from just before the request is sent, so they include the network trip from this laptop.

### 5.4 Reasoning (thinking) models, `reasoning_content` and `reasoning_effort`

**Plain language.** Some modern models "think" first: they write a hidden chain of reasoning, then the answer. This improves hard problems but adds delay and costs tokens. For a quick spoken answer it is mostly wasted time.

**Precisely.** Thinking text is streamed in a separate field, `delta.reasoning_content` (some hosts call it `reasoning`; `StreamAccumulator.feed()` accepts both), apart from `delta.content`. You pay for reasoning tokens as output tokens. Many "fast" models on Nebius think by default, which the smoke test showed:

- GLM-5.3-Flash reasoned through all 200 allowed tokens, first token at 13.56 s and no spoken text.
- Nemotron wrote its thinking *into the answer text* ("Here's a thinking process"), which would be read aloud.
- DeepSeek Flash reasoned for about 600 characters before answering.
- Qwen3-30B-A3B-Instruct has no thinking mode.

The control is the request field `reasoning_effort`. A thinking-off probe (8 requests, about $0.0016) found:

| Model | Result |
|---|---|
| Nemotron, DeepSeek Flash | `reasoning_effort: "none"` (a documented Nebius value) and `chat_template_kwargs` both turn thinking off; first spoken word at about 0.63 to 0.68 s |
| gpt-oss-120b | Rejects `"none"` with HTTP 400 (Harmony does not support it), so it keeps `"low"` |
| GLM-5.3-Flash | Kept thinking with `reasoning_effort: "none"`, with `chat_template_kwargs.enable_thinking: false`, and with `thinking.type: "disabled"`; no way found to switch it off on Nebius, so it was benchmarked with its default to show the cost of thinking |

The final configuration is the `EXTRA_BODY` dictionary in `nebius_bench.py`.

### 5.5 Tokens, tokens per second, and cost math

A **token** is a piece of text (a short word or part of a word) that models read and write; roughly 4 English characters. Providers bill input tokens and output tokens at different prices, quoted per million tokens. `cost_usd()` is

`(prompt_tokens * price_in + completion_tokens * price_out) / 1,000,000`

Example: DeepSeek Flash at $0.30 in and $1.20 out per million, with a 450-token prompt and a 110-token answer, costs (450 × 0.30 + 110 × 1.20) / 1,000,000, about $0.00027, which matches the measured $0.00026 per answer.

**Tokens per second** is the decode speed after the first token: `tokens_per_second()` divides the completion tokens by `total_s - first_token_s` (guarded against zero). Reasoning tokens count too, so a thinking model can show a high rate while still being slow to speak. The medians were Nemotron 250.9, gpt-oss 216.2, GLM-5.3-Flash 154.1, DeepSeek Flash 95.5 and Qwen 48.0 tokens per second. For speech, even 48 tokens per second is far faster than a person talks, so first spoken text matters more than decode speed.

### 5.6 LLM-as-judge: anonymised, shuffled answers, and its biases

**Plain language.** To grade 300 answers a person would need hours, so another LLM grades them using the same checklist.

**Precisely.** Design choices in the code:

- All models' answers to one question are shown together, so the judge compares like with like.
- `anonymize()` shuffles the answers with a seeded `random.Random` (models sorted first, so a re-run builds the identical prompt) and replaces names with letters. This stops the judge from favouring a famous model name and spreads any "first answer looks better" position bias.
- The judge gets `must_cover` and `must_avoid` lists written with each question, so scoring is anchored to facts and not to taste.
- The reply must be JSON, validated by `parse_judge()`: every label present and every criterion an integer from 1 to 5. Fenced code blocks and extra text around the JSON are tolerated; anything else is an error.
- Judge temperature is 0.0, for repeatability.

Known biases (also listed in section 7.6): an LLM judge can prefer its own model family (the judge here, DeepSeek-V4-Pro, is the same family as the winner, DeepSeek Flash), can prefer longer answers (the prompt tells it to ignore length), and is lenient (many 5s, a ceiling effect that hides differences). That is why the lead also read a sample of answers by hand.

### 5.7 The reserve and settle budget pattern with an `asyncio.Lock`

Several requests can be in flight at once, so "check the money, then spend" is a race: two requests could both see enough money and together overspend. `Budget` solves it:

- `reserve(worst_case)` runs under an `asyncio.Lock`. It refuses if `spent + reserved + worst_case > max_usd`; otherwise it adds the worst case to `reserved` and returns true. Once one reservation is refused, `exhausted` is set and every later reservation is refused too.
- `settle(reserved, actual)` removes the reservation and adds the real cost to `spent`.

An `asyncio.Lock` is a mutex for coroutines: only one coroutine at a time runs the code inside `async with self._lock`. A test (`test_budget_concurrent_reservations_never_exceed_cap`) fires many reservations at once and checks that the cap holds.

Two fixes the lead made during review, **before any money was spent**:

1. A request that failed or timed out used to count $0. A broken stream may still be billed but gives no usage numbers, so now it is charged its worst case (`actual = worst` in the `except` block).
2. The cap used to apply per run. Now `execute()` passes the money already recorded in the cache as `already_spent`, so repeated runs can never go past `--max-usd` in total.

Each fix has a test (`test_failed_request_is_charged_its_worst_case`, `test_budget_cap_includes_money_already_spent_in_cache`).

### 5.8 JSONL cache and the dry-run pattern

**JSONL cache.** `results.jsonl` holds one JSON record per line, keyed `phase|model|question|repeat` (judge records use the question and the judge model). `load_cache()` reads it at start; `append_cache()` adds a line after each success. Reasons: a re-run sends only what is missing (so a crash or a summary change costs nothing), results are saved at once, and a line-per-record file is easy to inspect and append to safely. Records store the answer text, up to 4000 characters of reasoning, timings, token counts, cost and a `dry_run` flag.

**Dry run.** `--dry-run` swaps in `FakeStreamer`, which produces a few chunks with tiny sleeps, some fake reasoning and a usage chunk, and writes to separate `_dryrun` files. It tests the whole pipeline (planning, budget, cache, judge parsing, summary) without a key, a network or any cost. The plan printout is the same idea: it shows the worst-case cost before anything is sent.

### 5.9 asyncio concurrency: models in parallel, one model's requests in sequence

`asyncio` runs many waiting tasks on one thread; while one request waits for the network, another can make progress. `run_phase()` uses `asyncio.gather` so the five models are measured at the same time, which makes the run fast. Inside each model's group, requests run one after another, so a model never competes with itself, and latency numbers are not inflated by self-made load. `httpx.AsyncClient` is shared by all requests. Two guards: a 120 s timeout (`asyncio.timeout`) and retry on HTTP 429 (Too Many Requests) that sleeps for the `Retry-After` header up to 3 times. A 429 never happened in the real run, so that path is covered only by fakes.

### 5.10 Price per million tokens, and token estimates for the plan

Nebius quotes prices per million tokens. The plan estimates prompt tokens as characters divided by 3 (`CHARS_PER_PROMPT_TOKEN = 3`, deliberately pessimistic: fewer characters per token means more tokens, so the worst case stays an upper bound) and assumes the full `max_tokens` is used for output.

---

## 6. Integration with previous work

- **Depends on:** Step 001 (uv project, ruff and pytest settings), Step 002 (spike layout, the cache and dry-run habits) and Amendment 1 (LLMs run on Nebius, not on the laptop).
- **Contracts created for later steps:**
  - Environment variable: `NEBIUS_API_KEY` in `backend/.env`.
  - The chosen fast model and its request settings (`reasoning_effort: "none"` for DeepSeek V4.1 Flash; `"low"` for gpt-oss-120b as fallback), to be implemented in Pipecat's LLM service in Step 005.
  - The tutor system prompt in `common.py` (`TUTOR_SYSTEM_PROMPT`): a starting point, not final.
  - `questions.jsonl` can be re-used to re-test a model later.
- **Changed in existing files:** none in code. The lead also updates `docs/DECISIONS.md`, `DEVELOPMENT_PROGRESS.md` and `PROJECT_DOCUMENTATION.md`.
- **Migrations / backward compatibility:** none needed. No new dependencies: `httpx` and `python-dotenv` were already declared in Step 002.
- **Risks:** the spike code is not the product. Step 005 should reimplement streaming around Pipecat's LLM service rather than copy `NebiusStreamer`.

---

## 7. Testing and verification

### 7.1 Automated checks (run by the lead)

All inside `backend/`:

| Command | Result |
|---|---|
| `uv run pytest -q` | **51 passed** (21 earlier plus 30 new in `test_llm_spike.py`) |
| `uv run ruff check .` | clean |
| `uv run ruff format --check .` | clean |
| Plan printout with nothing cached | Sent 0 requests (nothing is sent without `--confirm-paid`) |
| Plan printout after the real runs | Shows 0 requests to send (the cache covers everything) |

What the new tests cover: cost and worst-case math; tokens-per-second guard; SSE line parsing; the stream accumulator (times, usage, estimate when usage is missing, error chunks); prompt contents; judge parsing (fences, surrounding text, bad shapes); deterministic anonymisation; statistics; the budget under concurrent reservations, after the first refusal, when too small, for failed requests, and including cached money; 429 retry and give-up; request body (streaming, usage option, model extras); a full dry run with the cache; judge skipping questions whose answers are missing; a bad judge reply being an error and not cached; and the command-line paths (plan only, missing key, missing questions file, dry run).

### 7.2 Real benchmark results

Latency was measured from this laptop in Pakistan at one time of day and **includes network time**. Source: `backend/spikes/outputs/llm/summary.md` (git-ignored).

**Fast models** (60 answers each = 20 doubts × 3 repeats; 0 errors; times in seconds)

| Model | First token med / p90 | First spoken text med / p90 | Tokens/s med | USD per answer | Judge overall (1 to 5) |
|---|--:|--:|--:|--:|--:|
| `Qwen/Qwen3-30B-A3B-Instruct-2507` | 0.61 / 0.72 | 0.61 / 0.72 | 48.0 | 0.00008 | 4.34 |
| `openai/gpt-oss-120b` | 0.56 / 0.66 | 0.67 / 0.81 | 216.2 | 0.00016 | 4.60 |
| `zai-org/GLM-5.3-Flash` | 0.81 / 1.07 | 3.33 / 4.76 | 154.1 | 0.00030 | 4.47 |
| `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 0.67 / 0.92 | 0.67 / 0.92 | 95.5 | 0.00026 | **4.83** |
| `nvidia/Nemotron-3_5-Lightning` | 0.59 / 0.68 | 0.59 / 0.68 | 250.9 | 0.00005 | 4.39 |

Judge scores by criterion (20 doubts, repeat 0 only):

| Model | Correct | Grounded | Covers | Spoken style | Language fit |
|---|--:|--:|--:|--:|--:|
| Qwen3-30B-A3B-Instruct | 4.40 | 4.15 | 3.65 | 4.65 | 4.85 |
| gpt-oss-120b | 4.70 | 4.70 | 4.05 | 4.60 | 4.95 |
| GLM-5.3-Flash | 4.50 | 4.50 | 4.15 | 4.55 | 4.65 |
| DeepSeek V4.1 Flash | 4.95 | 4.95 | 4.35 | 4.95 | 4.95 |
| Nemotron-3.5-Lightning | 4.50 | 4.35 | 3.90 | 4.45 | 4.75 |

**Deep models** (5 hard questions each; 0 errors)

| Model | First token med / p90 | First spoken text med / p90 | Tokens/s med | USD per answer | Judge overall |
|---|--:|--:|--:|--:|--:|
| `deepseek-ai/DeepSeek-V4-Pro-0813` | 0.80 / 0.88 | 1.69 / 2.58 | 124.5 | 0.00176 | 4.72 |
| `moonshotai/Kimi-K3` | 0.62 / 0.64 | 2.55 / 3.46 | 146.8 | 0.00783 | 4.80 |
| `zai-org/GLM-5.4` | 0.93 / 0.95 | 2.92 / 5.22 | 234.2 | 0.00403 | 4.76 |

**Spend and requests**

| Part | Requests | Cost |
|---|--:|--:|
| Smoke | 8 | $0.008 |
| Fast | 300 | $0.051 |
| Deep | 15 | $0.068 |
| Judge, failed first attempt (not cached) | 25 | about $0.118 (budget charged the worst case, $0.133) |
| Judge, second attempt | 25 | $0.066 |
| Probes and debug requests (not in the cache) | about 10 | about $0.009 |
| **Total** | **about 383** | **about $0.32** (cache-recorded $0.194, failed judge about $0.118, probes about $0.009) |

The "cumulative across cache" line in the tool's output ($0.19370) does **not** include the failed judge calls or the probes, which is why the real total is higher. The cap of $1.00 was never reached. The real cost of the 25 failed judge calls is estimated as 25 × $0.0047 from one debug request.

### 7.3 Checked by eye (not a measurement)

The lead read the answers to d01, d02, d10, d12 and d17 in full and counted style problems over all 60 answers per model:

| Model | Median words | Markdown | Emoji | Cut off | Notes |
|---|--:|--:|--:|--:|---|
| DeepSeek V4.1 Flash | 80 | 0 | 0 | 0 | Says clearly when the excerpt does not cover a question, then adds general knowledge |
| gpt-oss-120b | 86 | 4/60 (bold text) | 0 | 0 | Longer answers; one weak claim ("Mozart effect") on d12 |
| Qwen3-30B-A3B-Instruct | 86 | 3/60 | 1 | 0 | Calls the user "beta" |
| Nemotron-3.5-Lightning | 76 | 0 | 0 | 0 | On d12 said "From the excerpt" for music advice that is not in the excerpt (a grounding problem) |
| GLM-5.3-Flash | 96.5 | 0 | 0 | 5/60 cut off at 800 tokens | Thinking used up the token budget |

The sample answers in `summary.md` (d01 and d02) show the style differences: for d01, Qwen uses an emoji and calls the user "beta", while DeepSeek Flash and GLM-5.3-Flash read as clean spoken English. For the Roman Urdu doubt d02, GLM-5.3-Flash's saved sample stops in the middle of a sentence (thinking used the token limit), while gpt-oss and Qwen give longer answers than DeepSeek Flash.

### 7.4 Bugs, deviations and surprises

- **Most "fast" models think by default** (section 5.4), which would have made a naive benchmark measure thinking time instead of speaking time. Found by the smoke test, fixed with `EXTRA_BODY` after a probe.
- **The real run found a bug the fakes could not: all 25 judge requests failed** with "judge reply is not valid JSON". A debug request showed that DeepSeek-V4-Pro spent all 800 allowed tokens on reasoning (`finish_reason: length`, 3320 characters of reasoning, empty content, $0.0047). The failures were not cached (by design), but they were real spend of about $0.118. Fix: the judge request now sends `reasoning_effort: "none"`; the debug request then returned valid JSON in 2.3 s for $0.0027, and the re-run succeeded with 0 errors. Lesson: a fake streamer proves the plumbing, not the provider's behaviour, so the first real call of every new kind should be a tiny one.
- **Review fixes before spending** (section 5.7): failed requests charged their worst case, and the cap made cumulative across runs.
- The judge re-run used `--max-usd 0.87` instead of the default, because the cache does not know about the failed judge spend and probes; the figure keeps the true total below $1.00.

### 7.5 Manual tests for you

From `backend/` in a PowerShell window (use the full path to `uv` if it is not on PATH):

```powershell
cd backend                                    # required: from the repo root, uv finds no project and tests fail with "No module named 'spikes'"
uv run pytest -q                              # expect: 51 passed
uv run python -m spikes.llm.nebius_bench      # no key needed; expect "0 requests to send"
```

Then:

1. Open `backend\spikes\outputs\llm\summary.md`. Read the d01 and d02 sample answers of each model and tell me **which Roman Urdu feels most natural to you**. The judge and I cannot hear your taste; this is the one quality check only you can do.
2. Optional: open the Nebius dashboard and check that today's usage matches about $0.32.
3. Do not run with `--confirm-paid` again unless you want to spend more; the cache would send nothing anyway.

### 7.6 Not verified and limitations

- **Judge bias.** The judge is DeepSeek-V4-Pro, the same family as the winning DeepSeek Flash, so a self-preference bias is possible. It was partly checked by the lead's own reading, which agreed, but that is not independent proof.
- **Lenient scores.** Many 5s (a ceiling effect) and the judge ran without thinking, so differences between good models are compressed.
- **Small samples.** 20 doubts and 5 hard questions. The deep-model ranking (4.72, 4.80, 4.76) is within noise.
- **Latency context.** Numbers come from this laptop's home internet in Pakistan at one time of day, and include the network trip.
- **No voices yet.** TTS is not involved; the sound of the answers is untested (Steps 004 and 005).
- **Synthetic excerpts.** Not from a real book, so grounding on messy real text (OCR errors, tables) is untested.
- **Cost accounting.** The tool's "cumulative across cache" figure leaves out the failed judge calls and the probes. Whether Nebius bills a request that fails mid-stream is not verified, which is why failures are charged their worst case.
- **429 handling** never triggered in real use, so it is tested only with fakes.
- **Roman Urdu style.** The "light touch" was judged by an LLM and by the lead, not yet by your ear.
- **Deep-model thinking.** Deep models were run with their default thinking and 4000 output tokens; their long-answer behaviour on real research tasks is untested.

---

## 8. Repository changes

| Path | Change | Why |
|---|---|---|
| [`backend/spikes/llm/__init__.py`](../../backend/spikes/llm/__init__.py) | Created | Makes `spikes.llm` a package |
| [`backend/spikes/llm/list_models.py`](../../backend/spikes/llm/list_models.py) | Created | Free model and price lister |
| [`backend/spikes/llm/common.py`](../../backend/spikes/llm/common.py) | Created | Prompts, cost math, SSE and judge parsing, statistics |
| [`backend/spikes/llm/nebius_bench.py`](../../backend/spikes/llm/nebius_bench.py) | Created | Benchmark runner with budget, cache and judge |
| [`backend/spikes/llm/questions.jsonl`](../../backend/spikes/llm/questions.jsonl) | Created | 25 questions (20 doubts, 5 hard) |
| [`backend/tests/test_llm_spike.py`](../../backend/tests/test_llm_spike.py) | Created | 30 tests |
| [`docs/DECISIONS.md`](../DECISIONS.md), `DEVELOPMENT_PROGRESS.md`, `PROJECT_DOCUMENTATION.md` | Modified by the lead | Decision and status |
| `docs/development/003-nebius-fast-model-benchmark.md` | Created | This report |

**Git-ignored, not committed:** `backend/spikes/outputs/llm/` (`models.json`, `results.jsonl`, `summary.md`, the run logs). **Dependency changes:** none. **Commit:** nothing is committed or pushed until you approve.

---

## 9. State of the product after this step

| Item | State |
|---|---|
| Live speech-to-text (Groq turbo, with fallbacks) | Decided, measured (Step 002) |
| Live fast LLM (DeepSeek V4.1 Flash, thinking off; fallback gpt-oss-120b) | **Decided by measurement; awaiting your approval** |
| Deep LLM | Tentative (DeepSeek-V4-Pro); revisit in Phase 4 |
| Live TTS voice | Pending (Step 004) |
| Reusable LLM benchmark and question set | Complete and tested |
| Anything the user can hear or see in an app | **None yet.** No product code exists |
| Phases 1 to 6 and Steps 004 to 008 | Pending |

---

## 10. Next step

**Proposed Step 004: Live TTS ear test** (Kokoro on CPU against Sarvam; Azure was dropped). You listen to the same Hinglish sentences from each voice and pick the one for live answers. It needs nothing paid from Nebius. Sarvam may need an account or key; I will check its free tier when we get there.

- **Why it follows:** the voice loop (Step 005) needs the STT choice (002), the LLM choice (003) and the voice choice (004). Step 004 is independent of this step, so it can start as soon as you approve this report.
- **Acceptance criteria:** as in the roadmap row: you have listened to the candidates and picked a voice, and the choice and its measured speed are recorded in `docs/DECISIONS.md`.
- **Needed from you:**
  1. Approve this report and the proposed LLM choice (DeepSeek V4.1 Flash with thinking off; gpt-oss-120b as fallback), or ask for changes.
  2. Tell me which Roman Urdu answers read most natural (section 7.5).
  3. Approve Step 004 and, if needed, create the Sarvam account when I ask.

I will not start Step 004 until you approve this report.

---

## Update (2026-12-17): approved and pushed

- The user approved this step and asked for it to be committed and pushed, with the commit and push done by a Haiku subagent (mechanical task, low effort). The chosen live model, fallback and tentative deep model in section 3 and `docs/DECISIONS.md` are now final for Step 005.
- Correction after the report was written: the user ran the manual-test commands from the repository root and got `No module named 'spikes'`. The code was fine; `uv` only finds the project from `backend/`. Section 7's manual-test block now starts with `cd backend`, and the same commands passed from `backend/` (51 passed, 0 requests to send).
