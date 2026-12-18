# 004 — Live TTS ear test

| | |
|---|---|
| Step | 004 |
| Title | Live TTS ear test (which voice speaks the tutor's live answers) |
| Date | 2026-12-17 to 2026-12-18 |
| Phase | Phase 0 (setup and spikes) in [PLAN.md](../../PLAN.md) |
| Status | **Done, awaiting user approval** |
| Product code changed | None. Only spike code under `backend/spikes/tts/`, tests, one dependency group entry and `.env.example` |

This report follows [DOCUMENTATION_STANDARD.md](../DOCUMENTATION_STANDARD.md). The scope comes from [report 000](000-project-discovery.md) (roadmap row 004 and Amendment 1). The previous step is [003](003-nebius-fast-model-benchmark.md). Measured numbers and the final choice are also recorded in the "Live Hinglish voice" section of [docs/DECISIONS.md](../DECISIONS.md).

---

## 1. Step overview

**Goal.** Choose the voice that speaks the tutor's live answers. The tutor writes English technical terms with Hindi/Urdu words around them ("Hinglish"). The voice must pronounce this correctly, because a wrong pronunciation breaks trust in a tutor. The decision was made by **your ears** (a blind listening test), with timing and cost measured next to it.

**Scope that actually ran**

- 10 tutor answers from Step 003, each trimmed to its first 2 sentences (2,308 characters in Roman script, 2,113 characters in Devanagari script).
- 7 voices from three families: Kokoro (local, 3 voices), Sarvam Bulbul (cloud, 2 voices) and Piper (local, 2 voices).
- 70 clips, one blind listening page, your ratings from 1 to 5.
- Research on more options (ElevenLabs and its open-source rivals, and later whether Sarvam can run locally). These were researched, not all tested (section 3).

**Prerequisites.** Step 001 (uv project), Step 002 (spike layout, caching habit), Step 003 (the answers and the cheap rewrite model). You approved the plan first, then asked to also consider ElevenLabs and its open-source rivals, and said "download whatever is needed; tell me where to log in". You signed up for Sarvam yourself (see 7.4).

**Who did what.** Sonnet subagents (medium effort): three rounds of TTS option research, the benchmark script and listening page, and this report. A Haiku subagent (low effort) installed Kokoro, because that is a mechanical task. The lead session (Opus) did the runs, debugging, measurements and analysis, as the project rules say for hard or money-related work.

**Acceptance criteria** (roadmap row 004) and how they ended up:

| Criterion | Result |
|---|---|
| You listened to the candidates | Met: 70 clips, blind, 7 voices x 10 sentences |
| You picked a voice | Met: Sarvam `bulbul:v4-flash` for live answers |
| The choice and its measured speed recorded in `docs/DECISIONS.md` | Met, with a limit: speed is **full-clip** synthesis time, not live streaming latency (section 5.8, 7.6). Live latency is measured in Step 005 |
| Paid usage stayed small and approved | Met: 10 Nebius requests (worst case $0.0054) and 20 Sarvam requests (about 4,226 characters, roughly 10 to 13 rupees by the documented prices) |
| A fallback decided | Met: Sarvam `bulbul:v3`; if Sarvam is unavailable, the tutor shows the text instead of speaking (section 3). **No Kokoro or other local voice** |

---

## 2. What was built

1. **Pure helpers:** [`backend/spikes/tts/common.py`](../../backend/spikes/tts/common.py). Sentence trimming, float-to-PCM conversion, WAV writing and reading, duration and real-time-factor math, the Sarvam reply parser, a streamed-audio collector and the statistics and summary table. No network and no models, so all of it is unit tested.
2. **Sentence maker:** [`backend/spikes/tts/make_sentences.py`](../../backend/spikes/tts/make_sentences.py). Picks 10 cached Step 003 answers, trims them to 2 sentences, and asks DeepSeek V4.1 Flash to rewrite the Hindi/Urdu words into Devanagari. Writes [`backend/spikes/tts/sentences.jsonl`](../../backend/spikes/tts/sentences.jsonl) (10 rows, each with a `roman` and a `devanagari` field).
3. **Benchmark runner:** [`backend/spikes/tts/tts_bench.py`](../../backend/spikes/tts/tts_bench.py). A table of 7 candidate voices, a gate that decides per voice whether to run it for real, fake it or skip it, and synthesizers for Kokoro (local), Sarvam (REST) and ElevenLabs (written and tested with fakes, but never run for real).
4. **Blind listening page generator:** [`backend/spikes/tts/make_listen_page.py`](../../backend/spikes/tts/make_listen_page.py). Produces one HTML file with all clips, shuffled labels, a rating box per clip, Reveal and Copy JSON buttons.
5. **Your ratings:** [`backend/spikes/tts/ratings_2026-12-18.json`](../../backend/spikes/tts/ratings_2026-12-18.json), the copied result of the blind test.
6. **Tests:** [`backend/tests/test_tts_spike.py`](../../backend/tests/test_tts_spike.py), 25 new tests.
7. **Dependency and config:** `pipecat-ai[kokoro]==1.18.0` in the `spikes` dependency group, two new names in `backend/.env.example` (section 8).

Two extra experiments were run with throwaway scripts that are **not in the repository** (section 7.3): Kokoro with a quantized model and on the laptop GPU, and Piper Hindi voices.

**What the product can do after this step:** still nothing user-facing. The project now knows which voice to use, what text format it needs, what it costs, and has a repeatable ear-test kit.

**Deliberately not included**

- Any TTS code inside the product package `backend/src/ustaad/`. The voice loop is Step 005.
- Live streaming latency (Sarvam's WebSocket streaming was not tested).
- A real ElevenLabs test (you did not add a key).
- The narration voice for book reading (see the open question in section 10).

---

## 3. Why it was built

**The problem.** The tutor's live answers are spoken. If the voice mispronounces words, sounds robotic, or reads Roman Urdu with an English accent, the product fails even if the answer text is perfect. You told me the voice must be right.

**Why now.** The voice loop (Step 005) needs three choices made first: speech-to-text (Step 002), LLM (Step 003) and voice (this step).

**Why a blind listening test.** Quality of a voice is a matter of ear, not of a number I can compute. A blind test with hidden names and shuffled order protects against brand bias (section 5.9).

### Candidates and what research found

Research ran in three rounds (Sonnet subagents; claims about APIs were checked against official documentation through Context7 where possible).

**Round 1, the first list**

| Candidate | Kind | Outcome |
|---|---|---|
| Kokoro-82M | Local, CPU, open (Pipecat has `KokoroTTSService`) | Tested (3 voices) |
| Sarvam Bulbul | Cloud API (Pipecat has `SarvamTTSService`, WebSocket and HTTP) | Tested (2 models) |
| Piper `hi_IN` | Local, small, open | Tested later as an extra |
| Cloudflare Workers AI TTS | Cloud | Skipped: no Hindi |
| edge-tts | Unofficial wrapper of a Microsoft service | Skipped: unofficial, could break or be blocked |

Key finding of round 1: **Hindi voices expect Devanagari script.** The recommendation was that the LLM writes Hindi words in Devanagari and English technical terms in Latin letters (section 5.3).

**Round 2, ElevenLabs and open-source rivals (you asked for this)**

- ElevenLabs free tier: 10,000 credits per month, about 50 tutor answers on Flash v2.5, and **no commercial use on the free plan**. So it could only be a comparison. You did not add an ElevenLabs key, so it was **not tested**. The code for it exists in `tts_bench.py` and is tested only with fakes.
- Open-source "ElevenLabs competitors": Chatterbox (Resemble AI, multilingual including Hindi, about 0.5B parameters, archived August 2026), Fish Speech (restrictive license, 4B), XTTS-v2 (non-commercial license), Dia (English only), Orpheus. **None can run live on this CPU-only laptop** (32 GB RAM, 2 GB VRAM GPU).

**Round 3, "can Sarvam run locally?" (you asked after the test)**

- Bulbul has **no open weights**. Sarvam's Hugging Face organization holds language models and translation models only.
- Best open Hindi options: `ai4bharat/IndicF5` (0.4B, needs Roman-to-Devanagari preprocessing and a GPU of at least 6 GB, so a Kaggle T4 fits), `maya-research/veena-tts` (3B, Apache-2.0, GPU), and Chatterbox multilingual Hindi. None streams, and none can run live on this laptop. Their quality figures are self-reported by the model authors.
- Possible later use: pre-generating audio in batch on Kaggle, and an optional ear test of these later.

### Decision (yours, made with the question tool)

- **Live answer voice: Sarvam `bulbul:v4-flash`**, speaker `shubh_enhi_ads`. You rated it 4.9 out of 5, against at most 2.5 for every free local voice.
- **Fallback: Sarvam `bulbul:v3`**, speaker `shubh` (rated 5.0). You rated only the two Sarvam voices acceptable. **Kokoro is not used in the product at all**, and no other local voice replaces it. If Sarvam is unreachable or the credit is used up, the tutor **shows the answer as text instead of speaking it** (to be built in Step 005).
- **Cost control:** cache the synthesized audio per answer text, so the same answer is never paid for twice. When the free credit ends, **you** decide on any recharge. About 87 rupees of credit remain, roughly 100 full answers at about 0.9 rupee for an answer of about 450 characters.
- **Text for the voice:** Hindi words in Devanagari, English technical terms in Latin letters.

Kokoro stays in this report only as a measured and rejected candidate. See section 10 for the separate question of English book narration.

---

## 4. How it works

### 4.1 Making the test sentences (`make_sentences.py`)

```text
uv run python -m spikes.tts.make_sentences                  -> prints a plan, sends nothing
uv run python -m spikes.tts.make_sentences --dry-run        -> fake rewrite, free, separate file
uv run python -m spikes.tts.make_sentences --confirm-paid   -> real, paid (10 Nebius requests)
```

1. `pick_rows()` reads the cached Step 003 results (`spikes/outputs/llm/results.jsonl`) and takes the answers of DeepSeek V4.1 Flash (phase `fast`, repeat 0) for the Roman Urdu questions listed in `PREFERRED_QUESTIONS`, first 10 that exist.
2. `first_sentences()` (in `common.py`) removes markdown noise and keeps the first two sentences. The sentence splitter also knows the Devanagari full stop (the danda, `।`).
3. `build_sentences()` asks the rewriter for the Devanagari form of each row. A result already in `rewrites.jsonl` is never requested again, so a re-run sends 0 requests.
4. The real rewriter, `nebius_rewriter()`, sends a non-streaming `POST /chat/completions` to DeepSeek V4.1 Flash with temperature 0 and thinking off (the `EXTRA_BODY` setting found in Step 003), retries on HTTP 429, and fails loudly on any other error. The system prompt (`REWRITE_SYSTEM_PROMPT`) asks for Hindi/Urdu words in Devanagari and English technical terms in Latin letters, and for nothing else in the reply.
5. `clean_rewrite()` strips code fences and wrapping quotes in case the model adds them anyway.
6. Money safety: the plan prints the worst-case cost first (`request_worst_case()` reuses `worst_case_cost` from Step 003); without `--confirm-paid` nothing is sent. The real run sent **10 requests, worst case $0.0054**.

**Observation worth keeping.** In 4 of the 10 rows (s01, s06, s09, s10) the model also wrote English terms in Devanagari (for example "पोज़िशनिंग" and "डेटाबेस") even though the prompt said to keep them in Latin letters. The product prompt must enforce this more strongly (section 10, risks).

### 4.2 Running the voices (`tts_bench.py`)

```text
uv run python -m spikes.tts.tts_bench --providers kokoro      -> local, free, real
uv run python -m spikes.tts.tts_bench                         -> plan, no keyed call
uv run python -m spikes.tts.tts_bench --dry-run               -> fakes for cloud voices
uv run python -m spikes.tts.tts_bench --providers sarvam --confirm-paid   -> real, paid
```

**The candidate table.** The `CANDIDATES` tuple holds one `Candidate` per voice: name, provider, which text field it reads (`roman` or `devanagari`) and its parameters. It is the only block to edit to add a voice. The seven voices that were rated:

| Candidate | Provider | Text it reads |
|---|---|---|
| `kokoro_hf_alpha` (Hindi female) | Kokoro, local | Devanagari |
| `kokoro_hm_omega` (Hindi male) | Kokoro, local | Devanagari |
| `kokoro_af_heart` (English voice) | Kokoro, local | Roman |
| `sarvam_v3` (`shubh`) | Sarvam, cloud | Devanagari |
| `sarvam_v4_flash` (`shubh_enhi_ads`) | Sarvam, cloud | Devanagari |
| `piper_rohan`, `piper_priyamvada` | Piper, local, extra experiment | Devanagari |

The two ElevenLabs entries exist in the code but were never run.

**The gate, `decide_mode()`.** For each candidate it returns `real`, `fake` or `skip` with a reason:

- Kokoro is always `real` (local, free).
- With `--dry-run`, keyed providers are `fake` (a quiet sine tone, no network).
- A keyed provider with no key in the environment is `skip`.
- A keyed provider without `--confirm-paid` is `skip` ("not sent: needs --confirm-paid").
- Only the remaining case is `real`.

**One request, start to finish (Sarvam).**

1. `run_candidate()` loops over the sentences and the repeats. It skips any `candidate|sentence|repeat` key already in `results.jsonl`.
2. `sarvam_synth()` sends one `POST https://api.sarvam.ai/text-to-speech` with the header `api-subscription-key` and a JSON body `{text, language_code, model, speaker}`. The time from just before the send until the reply arrived is `total_s`.
3. `parse_sarvam_response()` checks the reply is `{"audios": ["<base64 WAV>"]}`, decodes the base64 strictly, and `wav_bytes_to_pcm()` checks it is 16-bit PCM.
4. `make_record()` computes the audio length and the real-time factor and writes one line to `results.jsonl`. For the first repeat only, `write_wav()` saves the clip as `clips/<candidate>/<id>.wav`.
5. A failed request is printed, counted as an error, **not retried** (it may have been billed) and not cached, so a later run can try it again deliberately.

**Kokoro.** `KokoroRunner` loads the model once (`load_s`), checks that each voice name exists in the voices file, runs one untimed warm-up, then times each sentence. Kokoro produces the whole clip in one go, so first audio equals total time.

### 4.3 The blind listening page (`make_listen_page.py`)

`build_page_data()` scans `clips/` and, for every sentence, shuffles the available voices with a seeded `random.Random(f"{seed}|{sentence id}")`, then labels them A, B, C and so on. The seed makes a rebuild produce the same order. `render_page()` embeds the data into an HTML template (replacing `</` with `<\/` inside the JSON so the data cannot close the script tag).

In the browser the page shows each sentence with one audio player per label, a 1 to 5 selector and a note box. Names are hidden until **Reveal**. **Copy results JSON** gives the ratings keyed by voice and sentence (not by label), which is how `ratings_2026-12-18.json` was produced.

### 4.4 What was run, in order

1. Research round 1, then your approval of the plan and the request to add ElevenLabs and rivals; research round 2.
2. Install Kokoro (Haiku subagent) and download its model files (section 5.5).
3. `make_sentences --confirm-paid`: 10 Nebius requests.
4. Kokoro run: 3 voices x 10 sentences x 2 repeats.
5. One tiny Sarvam request to check reachability from Pakistan (section 7.4), then the full Sarvam run: 20 requests, 0 errors.
6. Extra local experiments: Kokoro int8 and GPU, Piper Hindi (section 7.3).
7. Listening page built, served and rated by you; research round 3 on running Sarvam locally.

---

## 5. Technical learning breakdown

### 5.1 What text-to-speech (TTS) is

**Plain language.** A TTS system reads text aloud: you give it a sentence, it gives you an audio file.

**Precisely.** Modern neural TTS usually has two stages. First the text is turned into a sequence of **phonemes** (the sound units of a language; 5.2). Then a neural model turns the phonemes into a waveform: a long list of numbers, one per audio sample, that a sound card plays. In this spike the waveform is mono 16-bit PCM (`PCM_WIDTH_BYTES = 2`): each sample is a signed 16-bit integer, sampled at, for example, 24,000 samples per second (Kokoro) or whatever rate Sarvam returns. `float_to_pcm16()` converts the model's floating-point samples in the range -1 to 1 into those integers, **clipping** values outside the range instead of letting them wrap around (a wrapped value would be a loud click). `write_wav()` writes the integers inside a WAV container using Python's `wave` module.

### 5.2 Grapheme-to-phoneme (G2P), phonemes and espeak-ng

**Plain language.** Spelling does not tell you pronunciation ("through", "tough"). Before synthesis, something must decide how each word sounds.

**Precisely.** A **grapheme** is a written symbol; a **phoneme** is a sound unit. **G2P** converts the first into the second. Kokoro does this with **espeak-ng**, an old rule-based open-source speech synthesizer used here only for its phonemizer, through the `phonemizer` library (3.6.0) and `espeakng-loader` (0.2.4), which ships the espeak-ng library. Kokoro's `create(text, voice, speed, lang)` takes `lang` as an espeak voice name: `"hi"` for Hindi and `"en-us"` for American English (Pipecat maps its `Language.HI` to `"hi"`). Because the G2P stage is rule-based, it can be wrong for words it does not know, and the neural model then faithfully speaks the wrong phonemes. That is one likely reason you heard mispronounced words from the local voices. This is a plausible explanation from how the pipeline works; it was not isolated by an experiment.

### 5.3 Why Devanagari input matters

Hindi and Urdu spoken words are the same language, but Roman Urdu spelling ("mein", "hai", "nahi") has no standard. A Hindi voice built on Devanagari has learned the mapping from Devanagari letters to sounds, which is regular. Given Roman letters, it either reads them with English rules or guesses. Your results show it: the English voice reading Roman text (`kokoro_af_heart`) scored **1.6**, the worst of all.

So the product design is: the LLM writes **Hindi/Urdu words in Devanagari and English technical terms in Latin letters** (as the rewrite step did). The Sarvam voices handle the mixture well, reading "CAC" or "funnel" in English and the surrounding words in Hindi. The risk is the LLM writing English terms in Devanagari anyway (observed in 4 of 10 rows, section 4.1); that has to be controlled in the Step 005 prompt.

### 5.4 ONNX, ONNX Runtime and execution providers (CPU, DirectML)

**Plain language.** A model trained in one tool can be saved in a neutral file format so many programs can run it.

**Precisely.** **ONNX** (Open Neural Network Exchange) is that format: a graph of operations (nodes such as `Conv` or `ConvTranspose`) plus the learned weights. **ONNX Runtime** is the engine that executes the graph. It runs the nodes on an **execution provider**, a back end for a kind of hardware: the default is the CPU; others include CUDA (NVIDIA) and **DirectML** (Windows GPUs through DirectX). `kokoro-onnx` (0.6.1) runs Kokoro this way, which is why it needs no PyTorch.

Experiment: Kokoro on this laptop's GPU (an NVIDIA MX550 with 2 GB) through `onnxruntime-directml` **failed** with a DirectML error on the `ConvTranspose` node. So the GPU cannot be used for Kokoro here, and the CPU is the only local path. (Not tried: other providers such as CUDA.)

### 5.5 Model size, caching and the first download

Kokoro's model files download on first use into `~/.cache/pipecat/kokoro-onnx/` (the same cache Pipecat's `KokoroTTSService` uses; `KokoroRunner` calls Pipecat's `_ensure_model_files`). The fp32 model is 325.5 MB and the voices file is 28.2 MB, about **354 MB**, which took about **30 minutes** on this connection. Loading the model into memory takes **1.41 s**. Note that `_ensure_model_files` is an internal (underscore) function of Pipecat; the spike uses it for convenience, the product should not depend on it.

### 5.6 fp32 versus int8 quantization

**Plain language.** A model's weights are numbers. Storing them with fewer bits makes the file smaller and sometimes faster, at some cost in accuracy.

**Precisely.** fp32 stores each weight as a 32-bit float. **int8 quantization** stores 8-bit integers plus a scale, roughly a quarter of the size. Experiment with the official int8 Kokoro model (92 MB, from the kokoro-onnx GitHub release), first sentence only: fp32 median **4.20 s** (maximum 7.96 s), int8 median **3.76 s** (maximum 7.26 s). So int8 barely helps on this laptop: the CPU is the limit, not file size.

### 5.7 Real-time factor (RTF)

`rtf(total_s, audio_s)` is synthesis time divided by the length of the audio produced. Below 1.0 the voice is faster than playback; above 1.0 it cannot keep up. Example: 8.5 s of synthesis for 15.5 s of audio gives 0.55. In the code the helper returns infinity when audio length is zero (protecting against a divide by zero), and a test covers that. The measured RTFs were about 0.54 to 0.56 for Kokoro, 0.563 for Sarvam v3 and 0.365 for Sarvam v4-flash (section 7.2). An RTF under 1.0 alone does not make a voice good for live use, because with a non-streaming call you wait for the whole clip (next section).

### 5.8 Streaming versus non-streaming: first audio is not total time

**Plain language.** A non-streaming TTS call sends nothing until the entire clip is ready. A streaming call sends audio in small chunks as soon as they exist, so playback can start while the rest is still being made.

**Precisely.** For live speech the number that matters is **time to first audio**, not total synthesis time. In this spike Kokoro and Sarvam REST are non-streaming, so `first_audio_s` is set equal to `total_s` (see `sarvam_clip()` and `KokoroRunner.synth()`), and the numbers in this report are **full-clip times for a 2-sentence clip**. They overstate what a listener waits with streaming. The code has `collect_pcm_stream()` for a streamed reply: it records the clock when the first non-empty chunk arrives and trims a dangling half sample (an odd number of bytes would shift every later sample). Its clock is injected so tests are deterministic. Sarvam's WebSocket streaming and the sentence-by-sentence pipeline are measured in **Step 005**.

### 5.9 Blind A/B listening and why labels are shuffled

If you know a clip is "Sarvam" you tend to rate it by reputation; if you always hear the same voice first, order effects creep in. So: names are hidden until Reveal (blind), and for every sentence the order of voices is shuffled (`random.Random` seeded per sentence, so the page is reproducible). Ratings are stored by voice and sentence, never by label, so the shuffle cannot corrupt the results. Your result was strong and consistent: Sarvam voices got 5s on nearly every sentence (section 7.2), which is unlikely to be an ordering artifact.

### 5.10 `localStorage`, and when it is unavailable

`localStorage` is a small key-value store that every browser keeps per site, which survives reloads. The page saves ratings there under the key `ustaad-tts-ratings-v1`. During testing a bug appeared: in the Claude app's browser pane `localStorage` access is denied and the first version of the page crashed. The fix wraps the access in `try/catch` and falls back to an in-memory object, with the Copy JSON button as the way to keep results.

### 5.11 Serving local files and binding to `127.0.0.1`

Two more surprises with the embedded browser: it could not play local `file://` audio, and later gave no sound at all. The fix was to serve the folder with Python's built-in web server and open it in your normal browser:

`python -m http.server 8765 --bind 127.0.0.1 --directory spikes/outputs/tts`

**Why `--bind 127.0.0.1`:** that address is the loopback interface, reachable only from this computer. Without it the server listens on all network interfaces and anyone on the same Wi-Fi could browse the folder. Port 8765 is arbitrary. The page loads clips by relative path (`clips/<voice>/<id>.wav`) so it works from that server.

### 5.12 Cloud TTS billing by characters, and why caching pays

Sarvam charges by the **number of characters sent**, not by seconds of audio. Documented prices (not verified on a bill): about 3 rupees per 1,000 characters for `bulbul:v3` and about 2 rupees per 1,000 for `bulbul:v4-flash`, after the free credit. The test sent 4,226 characters in total (10 sentences x 2 models, 2,113 Devanagari characters per model), roughly 10 to 13 rupees, matching the credit drop you observed. A typical live answer of about 450 characters costs about 0.9 rupee. Hence the cost control: **cache the audio per answer text**, so a repeated answer is free, and `summarize()` counts characters once per sentence (repeat 0 only), because that is what is billed.

Related design choices in the code: no automatic retry of a failed paid request (it might have been billed); `--confirm-paid` required for every keyed call; the plan printout (`plan_text`) shows requests and characters before anything is sent.

### 5.13 Sarvam API field names, and the SDK trap

Sarvam's documentation names the REST field `language_code`, while its Python SDK calls it `target_language_code` and sends `language_code` on the wire. Using the SDK name against the REST endpoint is wrong, so the spike uses `language_code` (value `"hi-IN"`), checked against the official documentation through Context7. Authentication is the header `api-subscription-key`. Never print the key; it lives only in the git-ignored `backend/.env` as `SARVAM_API_KEY`.

### 5.14 Piper, and licensing

Piper is a small, fast local TTS engine with Hindi voices (`hi_IN-rohan-medium` and `hi_IN-priyamvada-medium`, about 63 MB each, from the official `rhasspy/piper-voices` Hugging Face repository). The Piper code is **GPL-3.0**, a "copyleft" license: shipping it inside a product could force the product to be GPL as well. That is acceptable for a throwaway spike but is another reason not to adopt it. The voices rated 2.0 and 2.1, so the question did not arise.

### 5.15 Dry-run, caching and gating patterns, reused from Step 003

The same engineering habits as before: a plan printed before spending, a `--dry-run` that exercises the whole pipeline with fakes (for TTS a sine tone from `fake_tone_pcm()` instead of a voice), a JSONL cache keyed `candidate|sentence|repeat` so a re-run sends only what is missing, and separate dry-run output folders so fake clips can never be mixed into the real test.

### 5.16 Environment variables and dependency changes

- `SARVAM_API_KEY` (used) and `ELEVENLABS_API_KEY` (added for a test that did not happen) in `backend/.env.example`; the values live only in `backend/.env`.
- `pipecat-ai[kokoro]==1.18.0` was added to the **`spikes` dependency group** only, which pulled in `kokoro-onnx` 0.6.1, `phonemizer` 3.6.0 and `espeakng-loader` 0.2.4. The product dependencies are unchanged. Since Kokoro is rejected, this dependency may be removed again when the spikes are cleaned up; it was needed to measure and reject it.

---

## 6. Integration with previous work

- **Depends on:** Step 001 (uv, ruff, pytest), Step 002 (spike layout and caching habits), Step 003 (cached DeepSeek V4.1 Flash answers as test text, `worst_case_cost`, `EXTRA_BODY` for thinking-off, `BASE_URL` and `PRICES`; imported in `make_sentences.py` from `spikes.llm`).
- **Contracts created for later steps:**
  - Voice choice: Sarvam `bulbul:v4-flash`, speaker `shubh_enhi_ads`, `language_code` `hi-IN`; fallback `bulbul:v3`, speaker `shubh`; if neither is available, show text.
  - Text format: Hindi/Urdu words in Devanagari, English terms in Latin letters.
  - Environment variable `SARVAM_API_KEY`.
  - Audio cache keyed by answer text.
  - `ratings_2026-12-18.json` and `sentences.jsonl` as the reusable ear-test set (re-run the same page with new voices later).
- **Changed in existing files:** `backend/pyproject.toml` and `backend/uv.lock` (spikes group), `backend/.env.example`, `docs/DECISIONS.md`. No product code changed.
- **Migrations / backward compatibility:** none.
- **Risks:** Sarvam becomes a single cloud dependency for speech (a text fallback exists but loses the "hands-free" value). The spike code is not the product; Step 005 should use Pipecat's `SarvamTTSService` and reimplement caching around it instead of copying `sarvam_synth`.

---

## 7. Testing and verification

### 7.1 Automated checks (run by the lead)

All inside `backend/` (the lead reruns these before approval):

| Command | Result |
|---|---|
| `uv run pytest -q` | **75 passed** (50 earlier plus 25 new in `test_tts_spike.py`) |
| `uv run ruff check .` | clean |
| `uv run ruff format --check .` | clean |

What the new tests cover: the WAV write/read round trip and duration; `rtf` including zero audio; sentence trimming; the Sarvam reply parser with a valid reply and five bad shapes; garbage that is not a WAV; the stream collector (first-chunk time and the odd-byte trim); ElevenLabs refusing an empty stream; Sarvam's first audio equal to total time; choosing 10 answers in the right order and ignoring other models and repeats; the rewrite cache sending 0 requests the second time; code-fence and quote stripping; the plan text showing worst case and the gate; `make_sentences.main` sending nothing and writing nothing without `--confirm-paid`; the gate for every combination of key, flag and dry run; the character count in the plan; the run loop skipping cached clips, saving a clip, isolating an error and retrying only the failed one; summary statistics counting characters once; the listening page containing every clip exactly once, shuffling deterministically but differently per sentence, and skipping missing clips.

### 7.2 Real results

Source: your ratings in `ratings_2026-12-18.json` and the timing summary in `backend/spikes/outputs/tts/summary.md` (git-ignored). Times are **full-clip synthesis of a 2-sentence clip** from this laptop in Pakistan, non-streaming, **not live latency**.

| Voice | Runs on | Your mean rating (n=10) | Full-clip time median (p90) | RTF median |
|---|---|--:|--:|--:|
| Sarvam `bulbul:v3` (`shubh`) | Cloud | **5.0** | 6.49 s (9.63) | 0.563 |
| Sarvam `bulbul:v4-flash` (`shubh_enhi_ads`) | Cloud | **4.9** | 4.46 s (9.63) | 0.365 |
| Kokoro `hm_omega` | Laptop CPU | 2.5 | 8.87 s (12.35) | about 0.54 to 0.56 |
| Kokoro `hf_alpha` | Laptop CPU | 2.2 | 8.54 s (12.14) | about 0.54 to 0.56 |
| Piper `priyamvada` | Laptop CPU | 2.1 | first sentence only: 2.15 s | about 0.32 |
| Piper `rohan` | Laptop CPU | 2.0 | first sentence only: 1.74 s | about 0.32 |
| Kokoro `af_heart` (English voice, Roman text) | Laptop CPU | 1.6 | 8.45 s (10.57) | about 0.54 to 0.56 |

Kokoro: 3 voices x 10 sentences x 2 repeats. Sarvam: 10 sentences x 2 models, 1 repeat, 0 errors. The Piper numbers come from a separate scratch experiment on a single sentence (7.3), so they are not comparable with the full-clip numbers. Per-sentence ratings: both Sarvam voices got 5 on every sentence except one 4 for `sarvam_v4_flash` (s01); the local voices ranged from 1 to 4.

**Reading the results.** Quality is not close: the two Sarvam voices are at the ceiling and every local voice is between 1.6 and 2.5. v4-flash is faster (4.46 s against 6.49 s median) and cheaper per character than v3 for almost the same rating (4.9 against 5.0), which is why it is the live voice and v3 the fallback. The p90 of both is 9.63 s, so some clips are slow either way; streaming (Step 005) is expected to hide much of that, but that is **not yet measured**.

**Spend**

| Part | Requests | Cost |
|---|--:|---|
| Nebius rewrite (DeepSeek V4.1 Flash) | 10 | worst case $0.0054; actual not read from a bill |
| Sarvam reachability check | 1 | tiny |
| Sarvam ear test | 20 (0 errors) | 4,226 characters, roughly 10 to 13 rupees by documented prices (not verified on a bill) |
| Everything else (Kokoro, Piper) | local | free |

Free credit left: about 87 rupees (about 100 full answers).

### 7.3 Extra local experiments (scratch scripts outside the repository)

- Kokoro first sentence: fp32 vs int8 (5.6). Barely different.
- Kokoro on the GPU through `onnxruntime-directml`: failed on `ConvTranspose` (5.4).
- Piper `hi_IN` (piper-tts 1.9.2): first sentence median 1.74 s (rohan) and 2.15 s (priyamvada), RTF about 0.32. Faster than Kokoro but rated 2.0 and 2.1.
- Caveat for **all** local numbers: the laptop was on **battery (54%) in the Balanced power plan, with the CPU reporting 1.6 GHz**. The local timings are therefore pessimistic. This does not change the decision, because the local voices were rejected on **quality**, not speed.

### 7.4 Sarvam from Pakistan: website blocked, API works

Sarvam's website is geo-blocked in Pakistan, so you signed up through an India VPN and received 100 rupees of credit. Before spending anything the lead checked that the **API** works without a VPN: the laptop's exit country was confirmed as PK through `ipinfo.io`, then one tiny request returned HTTP 200 with audio in 2.12 s. Conclusion: only the website is blocked, the API is reachable from Pakistan. Whether Sarvam's terms allow use from outside its supported countries was **not reviewed** (section 7.6).

### 7.5 Bugs, deviations and surprises

- **The listening page crashed where `localStorage` was denied** (5.10). Fixed with a memory fallback.
- **The embedded browser could not play local files, and later gave no sound.** Fixed by serving the folder from `127.0.0.1:8765` and opening the page in your normal browser (5.11).
- **The LLM sometimes ignored "English terms in Latin letters"** (4.1): 4 of 10 rows.
- **Kokoro download took about 30 minutes** on this connection (5.5).
- **DirectML failed for Kokoro** (5.4).
- The SDK field name `target_language_code` is wrong for the REST endpoint (5.13); caught while reading the docs, before any paid call.
- A correction from you at the end of the step: I had assumed Kokoro would be the local fallback. You said only the two Sarvam voices are acceptable and Kokoro must not be used at all. The decision, `DECISIONS.md` and this report were changed to: fallback Sarvam v3, and text display if Sarvam is unavailable.

### 7.6 Manual tests for you

From `backend/` in PowerShell (use the full path to `uv` if it is not on PATH; do not run these from the repository root):

```powershell
cd backend
uv run pytest -q                                   # expect: 75 passed
uv run python -m spikes.tts.make_listen_page       # rebuilds the page, no network, no cost
python -m http.server 8765 --bind 127.0.0.1 --directory spikes/outputs/tts
```

Then open `http://127.0.0.1:8765/listen.html` in Chrome or Edge to listen again. Optionally open the Sarvam dashboard (through your VPN, since the website is blocked here) and check that the remaining credit is about 87 rupees. Do not run `make_sentences` or `tts_bench` with `--confirm-paid` again; the caches mean they would send nothing anyway for the same inputs.

### 7.7 Not verified and limitations

- **One listener and 10 sentences.** Your ears are the target user, but a larger test could change close calls (v3 against v4-flash is 5.0 against 4.9).
- **Latency is full-clip, non-streaming REST only.** Sarvam's WebSocket streaming is untested, so time to first audio in the live call is unknown until Step 005.
- **Local timings were measured on battery** in the Balanced plan; they are pessimistic.
- **Prices come from documentation,** not from a bill.
- **ElevenLabs was not tested** (no key). Its free plan also forbids commercial use.
- **Sarvam's terms for users outside its supported countries were not reviewed.** The API is reachable from Pakistan but that is not the same as being allowed.
- **Piper is GPL-3.0** (spike use only).
- **The mispronunciation explanation** (5.2) is a plausible cause, not a proven one.
- **Sarvam covers only the voice for Hinglish answers,** not English book narration (section 10).
- The sentences were short answers made by a cheap rewrite model, not long real tutoring answers; consistency over long text and with real book vocabulary is untested.
- Open-source Hindi models from round 3 (IndicF5, Veena, Chatterbox) were researched but **not listened to**, and their quality claims are the authors' own.

---

## 8. Repository changes

| Path | Change | Why |
|---|---|---|
| [`backend/spikes/tts/__init__.py`](../../backend/spikes/tts/__init__.py) | Created (package marker) | Makes `spikes.tts` a package |
| [`backend/spikes/tts/common.py`](../../backend/spikes/tts/common.py) | Created | Pure helpers (audio, parsing, statistics) |
| [`backend/spikes/tts/make_sentences.py`](../../backend/spikes/tts/make_sentences.py) | Created | Builds the 10 test sentences |
| [`backend/spikes/tts/sentences.jsonl`](../../backend/spikes/tts/sentences.jsonl) | Created | The 10 sentences (Roman and Devanagari) |
| [`backend/spikes/tts/tts_bench.py`](../../backend/spikes/tts/tts_bench.py) | Created | Runs and times the voices |
| [`backend/spikes/tts/make_listen_page.py`](../../backend/spikes/tts/make_listen_page.py) | Created | Blind listening page |
| [`backend/spikes/tts/ratings_2026-12-18.json`](../../backend/spikes/tts/ratings_2026-12-18.json) | Created | Your ratings |
| [`backend/tests/test_tts_spike.py`](../../backend/tests/test_tts_spike.py) | Created | 25 tests |
| `backend/pyproject.toml`, `backend/uv.lock` | Modified | `pipecat-ai[kokoro]==1.18.0` in the `spikes` group |
| `backend/.env.example` | Modified | Added `SARVAM_API_KEY` and `ELEVENLABS_API_KEY` (names only) |
| [`docs/DECISIONS.md`](../DECISIONS.md) | Modified | Live Hinglish voice section |
| `docs/development/004-live-tts-ear-test.md` | Created | This report |

(The status files `DEVELOPMENT_PROGRESS.md` and `PROJECT_DOCUMENTATION.md` are updated by the lead.) **Git-ignored, not committed:** `backend/spikes/outputs/tts/` (clips, `results.jsonl`, `rewrites.jsonl`, `summary.md`, `listen.html`) and `backend/.env`. **Commit:** nothing is committed or pushed until you approve. The repository is public; no secret was written to any tracked file.

---

## 9. State of the product after this step

| Item | State |
|---|---|
| Live speech-to-text (Groq turbo, with fallbacks) | Decided, measured (Step 002) |
| Live fast LLM (DeepSeek V4.1 Flash, thinking off; fallback gpt-oss-120b) | Decided, approved (Step 003) |
| **Live Hinglish voice (Sarvam `bulbul:v4-flash`; fallback `bulbul:v3`; if neither works, show text)** | **Decided by your ears; awaiting your approval of this report** |
| Kokoro, Piper and the other local voices for live answers | Tested and **rejected** |
| English book narration voice | **Open question** (section 10), not decided here |
| Streaming latency of the chosen voice | Not measured (Step 005) |
| Reusable ear-test kit (sentences, page, rating format) | Complete and tested |
| Anything the user can hear or see in an app | **None yet.** No product code exists |
| Steps 005 to 008 and Phases 1 to 6 | Pending |

---

## 10. Next step

**Proposed Step 005: voice loop spike.** Browser, SmallWebRTC, local VAD (voice activity detection), Groq speech-to-text, Nebius DeepSeek V4.1 Flash, Sarvam `bulbul:v4-flash` over its **WebSocket (streaming)**, back to the browser. If Sarvam is down or out of credit, the loop shows the answer as text. Measure **end of the user's speech to first audio** and **time to stop** when the user interrupts, and test the `bulbul:v3` fallback path.

- **Why it follows:** it joins the three choices made in Steps 002 to 004 and measures what this step could not: live latency.
- **Dependencies:** the audio cache design (per answer text), the prompt rule "Hindi words in Devanagari, English terms in Latin letters" with a check that catches English terms written in Devanagari (the 4 of 10 observation), and the Pipecat `SarvamTTSService`.
- **Acceptance criteria (proposed):** end-to-end loop works in a browser; end of speech to first audio is measured (median and p90); interrupt-to-silence time is measured; the text-only fallback works when Sarvam is unreachable.
- **Needed from you:**
  1. Approve this report (or ask for changes), including the choice of Sarvam v4-flash with v3 as fallback and **no Kokoro**.
  2. A **separate decision I am not making**: PLAN.md currently names Kokoro-82M for **English book narration** (pre-generated on Kaggle). This step rejected Kokoro for live Hinglish answers, not for narration, and I did not test English narration voices. Do you want Kokoro to stay as the narration candidate, to be ear-tested for narration later, or to be dropped?
  3. Approval of the Step 005 plan (I will present it first), headphones (to avoid the speaker feeding back into the microphone), and acceptance that Step 005 uses a small amount of Nebius credit and some Sarvam credit.
  4. Decide on a recharge of Sarvam when the free credit ends; until then nothing more is needed.

I will not start Step 005 until you approve this report and its plan.

## Update 2026-12-18: extra local voices, final decision and approval

After the blind test the user asked whether a free voice could run locally. Three more open models were tried on the laptop in parallel (scratch scripts outside the repo; CPU was shared, so times are pessimistic):

- **KittenTTS 2 Mini** (`KittenML/kitten-tts-2-mini`, Apache-2.0, 83 MB int8 ONNX, Devanagari input via espeak-ng, 4 Hindi voices). Voice `Arjun`: first sentence median 2.5 s (shared CPU); alone, a full 2-sentence clip took 3.75 s at speed 1.25 and 2.89 s at speed 1.5. No voice cloning in Mini.
- **Chatterbox Multilingual** (Resemble AI, MIT): 154.5 s for one 10.7 s clip (real-time factor about 14). Stopped by the user after one clip.
- **Indic-Mio** (`SPRINGLab/Indic-Mio`, 0.6B): 41–101 s per clip (real-time factor about 3); one clip ran far longer than its text. Stopped after 5 clips.

User's verdict: Sarvam v4-flash "extraordinary"; Kitten Arjun and Chatterbox "theek", similar to each other and better than Kokoro; Indic-Mio "bilkul achhi nahi".

Also researched (no accounts made): free GPU hosting for a live voice (Colab free forbids web services; Kaggle has no supported inbound endpoint; Hugging Face ZeroGPU 5 GPU-min/day; Modal $30/month credit) and Reddit reports on Hindi TTS (3 Olostep calls; no open model reported to beat Sarvam). A request to automate throwaway sign-ups for repeated free credits was declined as against Sarvam's terms.

**Final decision (user, 2026-12-18):** live voice Sarvam `bulbul:v4-flash`, fallback `bulbul:v3`, free backup voice KittenTTS 2 Mini `Arjun` at speed 1.25–1.5 (exact speed chosen in Step 005), then text. Recorded in [DECISIONS.md](../DECISIONS.md).

**Approval:** the user approved Step 004 on 2026-12-18 ("voices bhi hamari final ho gayi", move to the next step). Committed and pushed after approval.
