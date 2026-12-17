# 002 — Cloud speech-to-text spike

| | |
|---|---|
| Step | 002 |
| Title | Cloud speech-to-text spike (Groq and Cloudflare Workers AI) |
| Date | 2026-12-17 |
| Phase | Phase 0 (setup and spikes) in [PLAN.md](../../PLAN.md) |
| Status | **Complete. Approved by the user on 2026-12-17** (see the update at the end) |
| Product code changed | None. Only spike code under `backend/spikes/` and tests |

This report follows [DOCUMENTATION_STANDARD.md](../DOCUMENTATION_STANDARD.md). The scope comes from [report 000, Amendment 1, section A1.4](000-project-discovery.md) (the row for Step 002), which replaced the original "local faster-whisper on the laptop CPU" plan. The measured numbers and final choices are in [docs/DECISIONS.md, "Speech-to-text (Step 002)"](../DECISIONS.md); this report links to them instead of repeating the whole table.

---

## 1. Step overview

**Goal.** Choose the speech-to-text (STT) service for the live voice call, with measured evidence: how fast is it from this laptop in Pakistan, how accurate is it on English, Urdu, Hindi and Hinglish, and what happens with noise. Also leave behind a reusable benchmark so the same test can be repeated later.

**Scope (planned in Amendment 1).** About 30 public clips: FLEURS English (`en_us`), Urdu (`ur_pk`), Hindi (`hi_in`); Hinglish code-switched speech; real noisy English; and clean clips mixed with DEMAND street noise at 20, 10 and 5 dB. Sent to Groq `whisper-large-v3-turbo` and `whisper-large-v3`. No heavy model runs on the laptop; it only sends HTTP requests.

**What actually ran** (differences are explained in section 3):

- 34 clips (266 s of audio): FLEURS English 6, Urdu 6, Hindi 4; Hinglish clean 8; CHiME-6 real noisy English 4; 6 clips mixed with street noise at 10 and 5 dB.
- Groq `whisper-large-v3-turbo` and `whisper-large-v3`, plus Cloudflare Workers AI `@cf/openai/whisper-large-v3-turbo` as the fallback.
- 146 real requests in total, 0 errors.

**Prerequisites.** Step 001 (uv project, ffmpeg). The user created the Groq, Cloudflare and Kaggle accounts and copied every key into `backend/.env` themselves (see section 4.5).

**Acceptance criteria** (Amendment 1, row 002) and how they ended up:

| Criterion | Result |
|---|---|
| Latency from this laptop to Groq measured | Met: median 0.52 s, p90 0.78 s, max 1.10 s for turbo |
| Word/character error rate measured per language | Met, with small samples (4 to 8 clips per group) |
| Language handling recorded (which script comes back) | Met: script profile per group in `summary.md` |
| Audio stays in git-ignored folders | Met (`git check-ignore` confirmed) |
| Request count recorded against the free tier | Met: Groq turbo 56/100, large-v3 34/100, Cloudflare 56 |
| Choice and fallback recorded in `docs/DECISIONS.md` | Met |

---

## 2. What was built

1. **A public test set builder:** [`backend/spikes/stt/fetch_data.py`](../../backend/spikes/stt/fetch_data.py) downloads the 34 clips into the git-ignored folder `backend/spikes/inputs/stt/` and writes `manifest.jsonl` (one line per clip: id, language, reference text, duration, licence, source URL). It is idempotent: a second run downloads nothing.
2. **Pure helper functions:** [`backend/spikes/stt/common.py`](../../backend/spikes/stt/common.py): `normalize_text`, `wer`, `cer`, `script_profile`, `mix_at_snr`. No network, no files, so they are unit tested.
3. **The benchmark runner:** [`backend/spikes/stt/groq_bench.py`](../../backend/spikes/stt/groq_bench.py). It plans jobs, sends them to Groq and/or Cloudflare with rate limiting and a cache, scores the results and writes a Markdown summary. It has a `--dry-run` mode that uses a fake transcriber.
4. **Attribution file:** [`backend/spikes/stt/SOURCES.md`](../../backend/spikes/stt/SOURCES.md) lists every dataset, its licence and citation. Audio itself is not committed.
5. **Tests:** [`backend/tests/test_stt_spike_common.py`](../../backend/tests/test_stt_spike_common.py) and [`backend/tests/test_stt_spike_bench.py`](../../backend/tests/test_stt_spike_bench.py).
6. **Dependencies and config:** a `spikes` dependency group (`groq`, `jiwer`, `httpx`, `python-dotenv`), installed by default through `[tool.uv] default-groups = ["dev", "spikes"]`, and `pythonpath = ["."]` for pytest in [`backend/pyproject.toml`](../../backend/pyproject.toml); new names in [`backend/.env.example`](../../backend/.env.example).
7. **A decision record:** the STT section in [`docs/DECISIONS.md`](../DECISIONS.md).

**What the product can do after this step:** still nothing user-facing. The project now has a measured choice of STT provider, a fallback chain, and a repeatable benchmark (section 9).

**Deliberately not included:**

- Any STT code inside the product package `backend/src/ustaad/`. The spike lives in `backend/spikes/`; Step 005 builds the real voice loop.
- Local Whisper on the laptop (dropped by Amendment 1).
- Tests with the user's own recordings, and real phone-microphone noise (wind, bike).
- Streaming (partial) transcription. Each request sends one whole clip.

---

## 3. Why it was built

**The problem.** The voice call is only as good as its first stage. If STT is slow or wrong, the tutor feels broken however good the LLM is. Report 000 named STT latency as the riskiest unknown. Amendment 1 moved it off the laptop CPU to free cloud services, so the question became: which service, and what is the fallback when the free daily limit runs out.

**Why now.** Step 005 (voice loop) needs a chosen STT service, and Step 004 and 003 do not depend on it, so it is measured first at no cost.

### Deviations from the plan, with reasons

| # | Plan | What happened | Why |
|---|---|---|---|
| a | Noise at 20, 10 and 5 dB | Noise mixed at **10 and 5 dB only** (`SNRS_DB = (10, 5)` in `fetch_data.py`) | The code does not record a reason; the level list was cut to keep the run inside the free request budget (each noisy clip costs one request per model and variant). Afterwards, 10 dB turned out to change results very little, so a cleaner 20 dB mix would have added little information. |
| b | Fetch FLEURS through the Hugging Face datasets-server rows API | FLEURS is read from the dataset's **original `test.tar.gz` plus `test.tsv`**, streaming only the first clips (a few MB per language) | The rows API returned HTTP 422 for `en_us` and `hi_in`, and the parquet files would have been 300 to 400 MB. Streaming the head of the archive is cheap. The Hinglish clips still use the rows API, which works for that dataset. |
| c | Roman-Urdu style-prompt variant on 18 clips | It ran on **22 clips** (Urdu 8, Hindi 4, Hinglish 10 including noisy ones) | The prompt variant is planned for every clip whose language is `ur`, `hi` or `hinglish`; counting the noisy mixes gives 22. 18 was an earlier estimate. |
| d | Groq only | **Cloudflare Workers AI was also measured** as the fallback (`--providers groq,cloudflare`) | The user handed over the remaining work and created a Cloudflare account, so the fallback could be measured instead of assumed. |
| e | Azure TTS as a candidate for Step 004 | **Azure for Students dropped** by the user (2026-12-17) | User decision. Step 004's live-TTS candidates are now Kokoro (CPU) and Sarvam. |

**Why Groq first.** Groq runs Whisper on its own chips, is free (100 requests per day per model) and answers in about half a second, which a CPU laptop cannot match. **Why Cloudflare as the fallback.** It runs the same turbo model with a separate free allowance, so it works as a second line when Groq's daily limit is spent.

**Why public datasets, not the user's voice.** The user has no time to record now (Amendment 1). Public data with reference transcripts is repeatable and shareable, and the licences are recorded in `SOURCES.md`.

---

## 4. How it works

### 4.1 Building the test set (`fetch_data.py`)

```text
python -m spikes.stt.fetch_data
  find_ffmpeg()                      env FFMPEG_PATH -> PATH -> known WinGet path
  build_fleurs(en_us 6, ur_pk 6, hi_in 4)
      read_tsv(test.tsv)             {file_name: raw_transcription}
      stream_first_wavs(test.tar.gz) stop after n wanted files
      to_wav_16k_mono()              ffmpeg: any audio -> 16 kHz mono WAV
  build_hinglish_split(hinglish_clean 8)   rows API, base64 audio embedded in each row
  build_hinglish_split(en_real_noisy_chime6 4)
  build_noisy()                      1 en + 1 ur + 1 hinglish clip, each at 10 and 5 dB
  write manifest.jsonl, print a summary table
```

Details worth knowing:

- Every clip becomes a **16 kHz mono 16-bit WAV**, the format Whisper works with.
- `MAX_CLIP_S = 20.0`: Hinglish clips longer than 20 s are skipped, because Groq's audio-seconds limits are tight.
- A fixed random seed (`SEED = 20261217`) makes the noise offsets identical on every run and machine.
- `entry()` builds each manifest line with `snr_db` defaulting to `None`. Paths in the manifest are relative to the input folder, so the folder can move.

### 4.2 Planning and running requests (`groq_bench.py`)

1. `main()` reads the manifest, parses `--providers` and `--max-requests`, and calls `build_transcribers()`. That function returns one callable per usable provider. A provider whose environment variables are missing is skipped with a one-line message, not a traceback.
2. `plan_jobs()` builds an ordered list of `Job` objects. For Groq: turbo "auto" on all clips, turbo "prompt" on the `ur/hi/hinglish` clips, then large-v3 "auto" on all clips. For Cloudflare: turbo "auto" then "prompt". Order matters: if a daily limit stops a run, the most valuable requests were already done.
3. `run_jobs()` walks the list. For each job it skips anything already in the cache, enforces the per-model request budget and the minimum spacing between requests (6.5 s for Groq, 1 s for Cloudflare), calls the transcriber, and appends one JSON line to `results.jsonl`. Errors are printed and **not cached**, so a re-run retries them.
4. `build_summary()` joins the cache with the manifest, computes WER, CER and the script profile per record, groups by provider, model, variant and group (language/condition/SNR), and writes `summary.md`.

### 4.3 The two request styles

- **Groq** uses the official Python SDK: `client.audio.transcriptions.create(file=..., model=..., temperature=0.0, response_format="json")`. The `prompt` field carries the style prompt. `max_retries=0` turns off the SDK's own retrying, because the runner handles `429` itself.
- **Cloudflare** is a plain REST call with `httpx`: `POST /client/v4/accounts/{account_id}/ai/run/@cf/openai/whisper-large-v3-turbo`, JSON body `{"audio": "<base64 wav>", "task": "transcribe"}`, plus `initial_prompt` for the prompt variant. The reply is `{"success": true, "result": {"text": ...}}`, parsed by `parse_cloudflare_response()`.

The request format was taken from Cloudflare's Workers AI model page (read through Context7). That page did not show the `result.text` response envelope; it was confirmed by a real 2-request probe before the full run.

### 4.4 Rate limits and the cache

`send_with_rate_limit_handling()` wraps a transcriber. On a `429`, it reads `Retry-After`. A short wait (at most `DAILY_RETRY_AFTER_S` = 120 s) is slept and retried up to `MAX_429_RETRIES` = 3 times. A long wait, a message mentioning "per day", "rpd", "daily" or "neurons", or the last retry raises `DailyLimitError`; `run_jobs()` then stops that model but keeps everything gathered so far. Latency is measured inside the transcriber, so waiting for a 429 never inflates it.

The cache is `results.jsonl`, one JSON record per line, keyed by `provider|clip|model|variant` (Groq keys omit the provider prefix so that old lines stay valid). `load_cache()` reads it into a dict; `append_cache()` adds a line after each success.

### 4.5 Accounts and keys

The user created the accounts. Claude opened the pages in the user's Chrome through the Claude in Chrome extension and filled only non-secret fields (key names, token permissions); **the user copied every key into `backend/.env` themselves**. Claude added the empty variable lines and the non-secret Cloudflare account id to `.env`, and only ever checked whether each line was filled, never printing a value. One exception, recorded for honesty: when the user asked Claude to look at Kaggle's "API Token is now available" pop-up, the token was visible in that screenshot. It was not copied anywhere; the user can regenerate it in Kaggle → Settings → API Tokens if they prefer.

- **Groq:** key named `ustaad-dev`.
- **Cloudflare:** token `ustaad-stt-fallback` with Workers AI Read/Edit. It was verified active through Cloudflare's token-verify API, and `whisper-large-v3-turbo` was listed on the account.
- **Kaggle:** token `ustaad-batch`, phone verified by the user. Checked with Kaggle CLI 2.2.5: a fake token fails with exit code 1, the real one resolves the username `saqibcheema981`. This is groundwork for Step 006.
  - The CLI from PyPI is missing its `six` dependency, so run it as `uv tool run --from "kaggle>=1.8" --with six kaggle ...`.
  - New-style Kaggle tokens are read from the `KAGGLE_API_TOKEN` environment variable (from the Kaggle CLI docs via Context7).
- `backend/.env.example` gained `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` and `KAGGLE_API_TOKEN`, and its Groq comment was corrected.

---

## 5. Technical learning breakdown

### 5.1 Whisper, turbo and large-v3

**Plain language.** Whisper is a speech-recognition model released by OpenAI. You give it audio; it gives back text. It was trained on a huge amount of multilingual audio, so it can detect the language by itself and handle accents and mixed-language speech reasonably well.

**Precisely.** `whisper-large-v3` is the biggest public Whisper model. `whisper-large-v3-turbo` is a pruned version with far fewer decoder layers, so it runs much faster with only a small accuracy loss. Both are served on Groq and (turbo) on Cloudflare. In this spike turbo was at least as accurate as large-v3 on our clips and slightly faster, so it is the default. The model names `@cf/openai/whisper-large-v3-turbo` (Cloudflare) and `whisper-large-v3-turbo` (Groq) are the same model on two different hosts.

### 5.2 WER and CER, and why CER leads for Urdu, Hindi and Hinglish

- **Word error rate (WER)** = (substituted + deleted + inserted words) divided by the number of words in the reference. 0.055 means about 5.5 words wrong per 100.
- **Character error rate (CER)** is the same formula on characters. Functions: `wer()` and `cer()` in `common.py`, both calling the `jiwer` library after normalisation. An empty reference gives 0.0 if the output is also empty, else 1.0.

**Why CER for Urdu, Hindi and Hinglish.** In these languages spelling and word boundaries vary a lot (for example, whether a compound is one word or two). One small spelling difference makes a whole word wrong in WER but only one character wrong in CER, so CER reflects "did we hear the right sounds" better. English has stable spelling, so WER is the main metric there. The summary file repeats this rule at the top.

### 5.3 Text normalisation before scoring

`normalize_text()` in `common.py` must run before scoring, otherwise differences that are not recognition mistakes would count as errors:

- Unicode NFC normalisation, then lowercase.
- Apostrophes (`'`, `’`, `ʼ`) are removed, not replaced by spaces, so "I'm" becomes "im", not "i m".
- Any character that is not a Letter, Number or Mark (Unicode categories L, N, M) becomes a space, then whitespace is collapsed. This removes punctuation including the Urdu full stop U+06D4.
- Combining **marks** are kept, because Devanagari vowel signs and Arabic-script diacritics belong to the word.

### 5.4 The script profile

`script_profile()` returns the fraction of letters that are `latin`, `arabic` (Urdu script), `devanagari` or `other`, decided by Unicode code-point ranges (`_SCRIPT_RANGES`: for example U+0900 to U+097F is Devanagari). The same Hinglish sentence can come back in Roman letters or Devanagari, and Whisper chooses by itself, so the product needs to know which script its transcripts use. Letters are counted with `str.isalpha()`; Latin letters are recognised by their Unicode name starting with "LATIN".

### 5.5 SNR and how `mix_at_snr` mixes noise

**Signal-to-noise ratio (SNR)** compares speech power with noise power, in decibels: `10 * log10(P_speech / P_noise)`. 10 dB means the speech has 10 times the power of the noise (quite audible noise); 5 dB is noisier; 0 dB means equal power.

`mix_at_snr(clean, noise, snr_db, rng)`:

1. Rotates the noise by a random offset (`np.roll`) and tiles or crops it to the clip length, so different clips hear different parts of the recording.
2. Computes the mean power of both signals and a scale `sqrt(P_clean / (P_noise * 10**(snr_db/10)))`.
3. Adds the scaled noise to the speech.
4. If the sum would clip (peak above 0.99), scales the whole mix down. Both parts shrink equally, so the SNR is unchanged and no distortion appears.

It raises `ValueError` for silent input, because SNR is undefined there. The tests check that the achieved SNR matches the target.

The noise itself is DEMAND `STRAFFIC` (street traffic, 16 kHz), channel 1 only.

### 5.6 Real-time factor, median, p90

- **Real-time factor (RTF)** = latency divided by audio length. 0.073 means a 10 s clip takes 0.73 s to transcribe. Below 1 is faster than real time. Here the latency is the wall-clock time of the HTTP call, so it includes the network trip from this laptop.
- **Median** is the typical request: half are faster. **p90** is the value that 90% of requests beat; the slowest 10% are worse.
- **Why p90 matters for a live call.** A conversation feels broken because of the slow requests, not the average ones. A median of 2.5 s with a p90 of 5.5 s (Cloudflare) means one reply in ten makes the user wait over 5 s. The summary reports both, using `statistics.median` and `numpy.percentile(lat, 90)`.

### 5.7 The cache and the free-tier budget

The cache file is `backend/spikes/outputs/stt/results.jsonl`, keyed `provider|clip|model|variant`. Reasons:

- **Re-runs cost nothing.** A re-run only sends jobs whose key is missing, so scoring changes, summary changes and crashes never waste free requests (Groq allows only 100 per model per day).
- **Crash safe.** Each result is appended immediately, so a stopped run keeps everything it finished.
- The `provider` prefix stops Cloudflare and Groq results for the same model name from colliding; Groq keys stay unprefixed so earlier cache lines remain valid.
- Each record has a `dry_run` flag, so fake results are never mixed into real summaries.

### 5.8 Rate limiting, 429 and Retry-After

Free tiers limit how many requests you may send. When you exceed it the server answers **HTTP 429 (Too Many Requests)** and often a **`Retry-After`** header saying how many seconds to wait. Groq's free tier allows 10 requests per minute and 100 per day per model, so the runner spaces requests 6.5 s apart (`MIN_INTERVAL_S`, with a safety margin over 6 s). The runner distinguishes "slow down" (short `Retry-After`: wait and retry) from "you are out for the day" (long `Retry-After` or a per-day message: stop that model, keep results). **This logic was never exercised against a real 429, because none occurred** (section 7).

### 5.9 The dry-run pattern

`--dry-run` replaces the network transcriber with `make_fake_transcriber()`, which returns the reference text with one word dropped and one swapped. It needs no key and no network, writes to separate files (`results_dryrun.jsonl`, `summary_dryrun.md`), and spaces nothing. It lets you test the entire pipeline (planning, cache, scoring, summary) for free, and it is how the second-run check "0 requests sent" was verified.

### 5.10 Why `initial_prompt` changes the output style

Whisper's decoder continues text. Text given in the `prompt` (Groq) or `initial_prompt` (Cloudflare) field is treated as if it came just before the audio, so the model imitates its style, including the writing system. `STYLE_PROMPT` is a Roman-letters Hinglish example, so the model tends to answer in Roman letters (for example "ab mail bhejne ke liye, sirf send button pere click karein"). The cost is that formal Urdu gets garbled (section 7). It is a style hint, not a language switch.

### 5.11 Groq SDK versus Cloudflare REST

| | Groq | Cloudflare Workers AI |
|---|---|---|
| Client | Official `groq` SDK (`make_groq_transcriber`) | Raw `httpx` POST (`make_cloudflare_transcriber`) |
| Audio | Multipart file upload | Base64 string inside JSON (`build_cloudflare_body`) |
| Prompt field | `prompt` | `initial_prompt` |
| Response | `result.text` on an SDK object | `{"success", "errors", "result": {"text"}}`, parsed and validated by `parse_cloudflare_response` |
| Errors | SDK raises `RateLimitError` | Runner raises `CloudflareRateLimit` carrying `retry_after` |
| Account | API key only | Account id plus token (in the URL and the `Authorization` header) |

### 5.12 uv dependency groups

`pyproject.toml` has `[dependency-groups]` named `dev` (pytest, ruff) and `spikes` (`groq`, `jiwer`, `httpx`, `python-dotenv`). A group is a named set of packages that are not part of the shipped application, so spike-only tools never end up in the product's runtime dependencies (`[project].dependencies`). Installed versions: groq 1.7.0, jiwer 4.0.0; `httpx` and `python-dotenv` were already in the lockfile through `groq` and `pipecat-ai`, but the spike imports them directly, so they are declared too (relying on another package's dependencies breaks silently when that package changes).

By default uv installs only the `dev` group. A test on a brand-new environment showed that plain `uv run pytest` then failed (`No module named 'groq'`), because the spike tests import the spike code. The fix is `[tool.uv] default-groups = ["dev", "spikes"]`: plain `uv run ...` now installs both groups (verified on a fresh environment: 20 passed), while a product-only install (`--no-default-groups`) still has no `groq` (verified). For pytest to import `spikes.stt...`, `pythonpath = ["."]` was added to the pytest settings.

The same file also holds a `# noqa: BLE001` and `# noqa: N818` comment in the runner. These tell ruff that a broad `except Exception` (so one bad clip cannot kill a run) and an exception class name are deliberate.

---

## 6. Integration with previous work

- **Depends on:** Step 001 (uv project, ffmpeg, ruff/pytest configuration) and report 000 Amendment 1 (the approved compute split).
- **Contracts created for later steps:**
  - Environment variable names: `GROQ_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `KAGGLE_API_TOKEN`.
  - The chosen STT chain: Groq turbo, then Groq large-v3, then Cloudflare turbo (Step 005 implements it in Pipecat).
  - The test set and `manifest.jsonl` format, reusable for later STT checks (for example a real noisy phone recording in Step 005).
- **Changed in existing files:** `backend/pyproject.toml` (new `spikes` group, `pythonpath`), `backend/.env.example`, `docs/DECISIONS.md`, `DEVELOPMENT_PROGRESS.md`, `PROJECT_DOCUMENTATION.md`. `uv.lock` changed because of the new group.
- **Migrations / backward compatibility:** none needed.
- **Risks:** the spike code is not the product. The cache, spacing and 429 logic will need to be reimplemented around Pipecat's STT service interface in Step 005, not copied.

---

## 7. Testing and verification

### 7.1 Automated checks (run by the lead, real output)

All inside `backend/`:

| Command | Result |
|---|---|
| `uv run pytest -q` | **20 passed** |
| `uv run ruff check .` | `All checks passed!` |
| `uv run ruff format --check .` | `10 files already formatted` |
| Dry-run, run twice | The second run sent 0 requests (cache works) |
| `git check-ignore` on audio inputs and outputs | Confirmed ignored |
| Brand-new environment (`UV_PROJECT_ENVIRONMENT` pointed at an empty folder), plain `uv run pytest -q` | **20 passed** (after the `default-groups` fix; before it: `No module named 'groq'`) |
| Product-only install (`uv run --no-default-groups`) | `groq` not installed, as intended |

What the tests cover (the two new files):

- `test_stt_spike_common.py`: normalisation (punctuation, Urdu full stop, Devanagari vowel marks), WER and CER on known pairs, script profile, and `mix_at_snr` hitting the target SNR (parametrised) and preventing clipping.
- `test_stt_spike_bench.py`: job planning counts and that the prompt variant runs only for non-English; the cache stops re-sending and the budget is per model; Cloudflare jobs and key format do not collide with Groq; Groq keys keep their old format; the Cloudflare request body (base64 audio, `initial_prompt` only for the prompt variant); Cloudflare response parsing; and a missing Cloudflare variable skipping the provider without a traceback.

### 7.2 Real benchmark results

146 real requests, 0 errors, none stopped early. Groq turbo 56 (34 auto plus 22 prompt), Groq large-v3 34, Cloudflare 56 (a 2-request probe, then 54 more). Full table: [DECISIONS.md](../DECISIONS.md) and `backend/spikes/outputs/stt/summary.md`.

Latency per model over all of its requests, measured from this laptop around the HTTP call only:

| Model | Median | p90 | Max | Median RTF |
|---|--:|--:|--:|--:|
| Groq `whisper-large-v3-turbo` | 0.52 s | 0.78 s | 1.10 s | 0.073 |
| Groq `whisper-large-v3` | 0.59 s | 0.89 s | 1.18 s | 0.091 |
| Cloudflare `@cf/openai/whisper-large-v3-turbo` | 2.46 s | 5.51 s | 10.19 s | 0.373 |

Key accuracy rows ("auto" variant, clean clips):

| Group | Groq turbo | Groq large-v3 | Cloudflare turbo |
|---|---|---|---|
| English (n=6) WER | 0.055 | 0.041 | 0.055 |
| Hindi (n=4) CER | 0.080 | 0.273 | 0.083 |
| Urdu (n=6) CER | 0.201 | 0.332 | 0.063 |
| Hinglish (n=8) CER | 0.630 | 0.637 | 0.726 |
| Real noisy English (n=4) WER | 0.490 | 0.552 | 0.543 |

Other findings from the table:

- Synthetic street noise at 10 and 5 dB barely changed Groq turbo results (one clip per language and level, so weak evidence).
- Real distant-microphone meeting audio (CHiME-6) gave about 50% WER for every provider.
- The Roman-Urdu prompt variant raised Groq turbo Urdu CER from 0.201 to 0.836 and Hindi from 0.080 to 0.510, so it is not used.
- Groq turbo returned Urdu clips mostly in Arabic script (83%) with a smaller share in Devanagari (17%); Cloudflare returned Urdu in Urdu script 100% of the time for the auto variant.

### 7.3 Checked by eye (not a measurement)

The lead compared outputs with references by hand:

- Hinglish outputs mostly have the right words, but English terms come out in Roman letters (for example "Mail Account Setup Dialog Box प्रदर्शित होता है") while the references are written entirely in Devanagari. This inflates the Hinglish WER and CER.
- Some Hinglish clips contain words from the neighbouring sentence (for example a leading "पर क्लिक करें" that is not in the reference), so the reference itself is imperfect. The Hinglish numbers overstate the real error.
- Groq large-v3 once returned an Urdu clip (`fleurs_ur_pk_001`) in Devanagari script.
- The prompt variant gives Roman output but garbles formal Urdu.

### 7.4 Bugs, deviations and surprises

- The Hugging Face rows API returned HTTP 422 for `en_us` and `hi_in`; fixed by switching FLEURS to streamed tarballs (section 3).
- Kaggle CLI 2.2.5 from PyPI misses its `six` dependency; worked around with `--with six`.
- The Cloudflare response envelope was not on the docs page used; confirmed by the 2-request probe.
- **Found in review:** the spike imported `httpx` and `python-dotenv` without declaring them, and a fresh checkout could not run `uv run pytest` because the `spikes` group was not installed by default. Fixed by declaring both packages and adding `default-groups` (section 5.12).
- No bugs were found in the scoring code beyond what the tests cover. No real-run errors occurred.

### 7.5 Manual tests for you

From `backend/` in a PowerShell window (use the full path to `uv` if it is not on PATH):

```powershell
uv run pytest                                 # expect: 20 passed
uv run ruff check .                           # expect: All checks passed!
uv run python -m spikes.stt.groq_bench --dry-run   # no network; expect a table titled "DRY RUN"
```

Then:

1. Open `backend\spikes\outputs\stt\summary.md` and look at the latency and CER columns; check that they match section 7.2.
2. Optional: play two or three files from `backend\spikes\inputs\stt\wav\` (for example `fleurs_ur_pk_001.wav` and one `hinglish_clean_*.wav`) and compare what you hear with `results.jsonl`'s `text` and the reference in `manifest.jsonl`.
3. Optional: `uv run python -m spikes.stt.fetch_data` should download nothing the second time. A real run (`uv run python -m spikes.stt.groq_bench`) sends no requests for cached clips; do not run it with `--max-requests` raised, to protect the daily free quota.

### 7.6 Not verified

- **Real 429 handling.** No 429 happened, so the retry, `Retry-After` and daily-stop logic is only tested with fakes.
- **Whether Groq's per-model daily limits are independent.** The docs list them per model; it was not proven by hitting a limit.
- **Cloudflare neuron usage per request.** Cloudflare's free tier counts "neurons"; how many one request uses was not read from the dashboard.
- **Wind and bike noise on a real phone microphone.** Only synthetic street noise and a distant-mic meeting recording were tested.
- **Small samples.** Groups have 4 to 8 clips, and each noise level has one clip per language; differences of a few percent are within noise.
- **Transcript script mixing.** Whisper picks the script itself (Urdu, Devanagari, Roman, sometimes mixed). How that looks in the UI is untested.
- **Latency from other networks.** Numbers come from this laptop's connection in Pakistan at one time of day.

---

## 8. Repository changes

| Path | Change | Why |
|---|---|---|
| [`backend/spikes/stt/common.py`](../../backend/spikes/stt/common.py) | Created | Scoring and noise-mixing helpers |
| [`backend/spikes/stt/fetch_data.py`](../../backend/spikes/stt/fetch_data.py) | Created | Build the public test set |
| [`backend/spikes/stt/groq_bench.py`](../../backend/spikes/stt/groq_bench.py) | Created | Benchmark runner (Groq and Cloudflare) |
| [`backend/spikes/stt/SOURCES.md`](../../backend/spikes/stt/SOURCES.md) | Created | Licences and attribution |
| [`backend/tests/test_stt_spike_common.py`](../../backend/tests/test_stt_spike_common.py) | Created | Unit tests for the helpers |
| [`backend/tests/test_stt_spike_bench.py`](../../backend/tests/test_stt_spike_bench.py) | Created | Tests for planning, cache, Cloudflare handling |
| [`backend/pyproject.toml`](../../backend/pyproject.toml) | Modified | `spikes` dependency group, `[tool.uv] default-groups`, pytest `pythonpath` |
| `backend/uv.lock` | Regenerated | New dependencies |
| [`backend/.env.example`](../../backend/.env.example) | Modified | Cloudflare and Kaggle variable names, corrected Groq comment |
| [`docs/DECISIONS.md`](../DECISIONS.md) | Modified | Speech-to-text decisions |
| `DEVELOPMENT_PROGRESS.md`, `PROJECT_DOCUMENTATION.md` | Modified | Status and guide |
| `docs/development/002-cloud-stt-spike.md` | Created | This report |

**Dependency changes:** group `spikes`: `groq` 1.7.0, `jiwer` 4.0.0, plus `httpx` and `python-dotenv` declared (same versions as already locked). Also changed: `docs/PREREQUISITES.md` (accounts done, Azure dropped, Kaggle CLI gotcha), `docs/CONTEXT.md` and `PLAN.md` (Azure dropped). **Git-ignored and not committed:** `backend/spikes/inputs/` (about 18 MB of WAV plus a street-noise file) and `backend/spikes/outputs/` (`results.jsonl`, `summary.md`). **Commit:** committed locally as the Step 002 commit. **Not pushed:** pushing to the public GitHub repository waits for the user's OK.

---

## 9. State of the product after this step

| Item | State |
|---|---|
| Choice of live STT (Groq turbo, with fallbacks) | **Decided, measured** |
| Fallback chain (Groq large-v3, then Cloudflare turbo) | Measured; not implemented in any pipeline |
| Reusable STT benchmark and public test set | Complete and tested |
| Groq, Cloudflare and Kaggle accounts and tokens | Set up by the user; Kaggle verified for Step 006 |
| Anything the user can hear or see in an app | **None yet.** No product code exists |
| Phases 1 to 6 and Steps 003 to 008 | Pending |

---

## 10. Next step

**Proposed Step 003: Nebius fast-model benchmark** (row 003 of the roadmap in [report 000](000-project-discovery.md)). It measures candidate fast LLMs on Nebius Token Factory for the live tutor: time to first token, tokens per second, answer quality on tutor-style questions in English with a light Roman Urdu touch, and cost per answer, so a model can be chosen for Step 005.

- **Dependencies:** this step (the spike layout and the habit of caching results); Step 004 does not depend on it.
- **Acceptance criteria:** as in the 000 roadmap row: measured latency, quality and cost per candidate recorded in `docs/DECISIONS.md`, and a fast-model choice made.
- **Needed from you before any call:**
  1. `NEBIUS_API_KEY` in `backend/.env` (your own action; never paste it in chat).
  2. **Your OK on a credit estimate.** Nebius is paid usage, so I will present the number of requests and the expected token cost first, and send nothing until you approve it.

I will not start Step 003 until you approve this report and that estimate.

---

## Update (2026-12-17): approved and pushed

- The user approved this step and asked for it to be pushed. The Step 002 commit and a follow-up docs commit (this update, the approval in `DEVELOPMENT_PROGRESS.md`, and a refreshed project `CLAUDE.md`) were pushed to `origin/main` on GitHub. Section 8's "Not pushed" line describes the state before this update.
- `CLAUDE.md` session-start rule changed at the user's request to save tokens: a new session reads `DEVELOPMENT_PROGRESS.md` and sections 9–10 of the latest report, and opens other sections or older reports only when the task needs them.
