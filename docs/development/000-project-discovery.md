# 000 — Project discovery, requirements, feasibility and roadmap

| | |
|---|---|
| Step | 000 |
| Title | Read-only project audit and proposed plan |
| Date | 2026-12-17 |
| Status | **Proposed — waiting for the user's approval** |
| Implementation code changed | None |

This report is the first deliverable required by [DEVELOPMENT_WORKFLOW.md](../DEVELOPMENT_WORKFLOW.md) (SDLC stages 0–4). It does not repeat the full product design: that lives in [PLAN.md](../../PLAN.md) and [CONTEXT.md](../CONTEXT.md). This report adds what those documents did not yet have: the audit of the real machine and tools, non-functional requirements, failure states, acceptance criteria, the QA strategy, conflicts between instruction files, and a step-by-step roadmap with approval gates.

---

## 1. Audit of the repository and machine (SDLC stage 0)

### 1.1 Repository

| Item | Finding |
|---|---|
| Files | `CLAUDE.md`, `PLAN.md`, `docs/CONTEXT.md`, plus the two instruction files added today (`docs/DEVELOPMENT_WORKFLOW.md`, `docs/DOCUMENTATION_STANDARD.md`) |
| Code | None. Nothing is implemented. |
| Git | **Not a Git repository.** No history, no `.gitignore`. |
| Existing reusable code | None |

### 1.2 Machine (measured 2026-12-17, read-only checks)

| Item | Found | Notes |
|---|---|---|
| CPU | Intel Core i5-1245U, 10 cores / 12 threads | **Laptop U-series (low-power) CPU.** Fine for development; CPU speech-to-text latency is the main open risk (see 4.2). |
| RAM | ~32 GB | Enough for Whisper + Kokoro + Docling together |
| GPU | NVIDIA GeForce MX550, 2 GB VRAM | Treated as CPU-only, as planned |
| Disk C: | 327 GB free | Enough for models (~5–10 GB) and book packs |
| Python | 3.12.8 installed; **default `python` is 3.14.8** | The project venv must be pinned to 3.12 explicitly |
| uv | **Not installed** | Needed (Python package and venv manager) |
| Node / npm | Node 26.14.0, npm 11.21.3 | PLAN.md said Node 22; see conflict C8 |
| git | 2.56.1 | Installed |
| ffmpeg | **Not installed** | Needed for audio decode/encode (Whisper input, Opus files) |
| LibreOffice, Calibre | **Not installed** | Needed only for PPTX/EPUB → PDF (Spike C) |
| Tailscale | **Not installed** | Needed only when the phone connects (Phase 2/3), not for Phase 0 |
| API keys in environment | NEBIUS_API_KEY, OLOSTEP_API_KEY, GROQ_API_KEY, HF_TOKEN: **none set** | The user must add them (see 5.3). Values were never printed. |

### 1.3 Tools available to Claude while building (not part of the product)

| Tool | State | Use in this project |
|---|---|---|
| superpowers plugin | Enabled | Process: planning, TDD, debugging, verification, code review |
| Context7 MCP | Connected (API-key server) | Current docs for Pipecat, Docling, FastAPI, React, etc. before writing code |
| Playwright MCP | Connected | Browser checks of the web app; end-to-end UI tests from Phase 2 |
| frontend-design plugin | Enabled | Reader and call-panel UI (Phase 2+) |
| security-guidance plugin | Enabled | Security checks while editing code |
| Olostep MCP connector | Connected | Only for Claude's own research. **The app cannot use this connector at runtime**; it needs its own Olostep API key (Phase 4). |
| Subagents | Available | Haiku / Sonnet / Opus chosen by task complexity (rule in CLAUDE.md) |

---

## 2. Requirements (SDLC stage 1)

Functional requirements, user journeys and options already decided are in [CONTEXT.md §2–5](../CONTEXT.md) and [PLAN.md §4](../../PLAN.md). Below are the parts the workflow requires that were missing.

### 2.1 Goals and users

- **Goal:** learn from books by listening (eating, riding), with a tutor that explains on demand, without spending money beyond Nebius/Olostep credits.
- **Users (v1):** one user, on laptop and phone. A portfolio showcase is a secondary goal.

### 2.2 Non-functional requirements (proposed targets, to be confirmed by measurement)

| Area | Requirement |
|---|---|
| Latency: answer | First audio of an answer within **~2–3 s** after the user stops speaking (PLAN Phase 3) |
| Latency: stop | Audio stops within **~0.5 s** of the user starting to speak (voice activity detection, before speech-to-text) |
| Latency: jump | A jump to a prepared paragraph starts within **~1 s** |
| Cost | Narration in Original mode uses **zero** LLM tokens. Every LLM call logs tokens per session. Book prep logs tokens per book. |
| Reliability | Book prep is resumable after a crash. A failed LLM/web call never kills the call; the tutor says it couldn't answer. |
| Privacy | Books stay on the user's machine. Only the text needed for a question (snippets, figure images) is sent to Nebius; only search queries go to Olostep. |
| Security | Backend binds to `127.0.0.1` (later the Tailscale interface only), never to the open internet. Secrets only in a git-ignored `.env`. Uploaded files are checked for type and size. |
| Accessibility | Web UI keyboard-usable, readable contrast, visible focus, works one-handed on phone. |
| Maintainability | Model names and prices in one config file; integrations behind small adapter classes; pinned dependency versions. |
| Scalability | Not a v1 goal (single user). PostgreSQL is the documented upgrade path. |

### 2.3 Inputs, outputs and failure states

| Input | Validation | Failure state and behaviour |
|---|---|---|
| Book file (PDF, scanned PDF, EPUB, PPTX) | Extension + magic bytes, size cap (proposed 200 MB) | Unsupported or corrupt file → clear error in the library page; prep job marked `failed` with the reason |
| Voice | VAD threshold; empty or noise-only transcripts ignored | Speech-to-text fails → "Sorry, dobara bolo" and keep listening |
| Voice command | Rule match first, LLM only for fuzzy requests | Ambiguous jump → tutor asks which match |
| LLM response | Streamed; structured outputs validated with SQLModel/Pydantic | Timeout / rate limit / invalid JSON → retry once, then a spoken fallback; never silence |
| Web research | Timeouts and caps per source | Olostep down → book-only report, labelled as such |

### 2.4 Assumptions and open items

- **A1.** The laptop stays on and awake while the phone is used away from home (accepted in PLAN §7).
- **A2.** The user will supply sample books (one text PDF, one scanned PDF, one EPUB, one PPTX) and ~5 diagram/table pages for Spikes C and D.
- **A3.** The user will record ~10 test sentences in their own voice (quiet room + outdoor/bike noise) for Spike B.
- **Out of scope for v1:** accounts, multi-user, hosting, offline answers, Android (Phase 6).

### 2.5 Acceptance criteria

Each PLAN.md phase has a "done when" (acceptance criteria at phase level). Each step in section 6 below has its own acceptance criteria. Acceptance criteria for Phases 1–6 will be broken down per step when that phase starts, and approved with the phase's step list.

---

## 3. Conflicts between instruction files and how they are resolved

| # | Conflict | Resolution (proposed) |
|---|---|---|
| C1 | The supplied generic `CLAUDE.md` would replace the project `CLAUDE.md` and lose all product context | **Merged** into one `CLAUDE.md`: project context kept, new mandatory rules and session-start steps added, both instruction files imported |
| C2 | The workflow's "Phase 0–5" (SDLC) collides with PLAN.md's "Phase 0–6" (product) | SDLC items are called **"SDLC stages"**; PLAN.md items stay **"Phases"**; each Phase is split into numbered **steps** |
| C3 | PLAN.md uses `docs/DECISIONS.md`; the standard uses per-step reports | Both: step reports explain the work; `DECISIONS.md` keeps measured numbers and final choices, linked from the reports |
| C4 | Old CLAUDE.md gates only at phase end ("done when"); the workflow gates after **every** step | The stricter rule wins: approval after every step |
| C5 | The standard says "clear English"; the user prefers Roman Urdu + English | Repository docs in English; chat with the user in Roman Urdu + English |
| C6 | The workflow assumes Git; the folder is not a repo | Step 001 runs `git init` (needs approval) |
| C7 | The user said "start build"; the workflow says no implementation before plan approval | This report is the start; code begins only after approval |
| C8 | PLAN.md says Node 22; Node 26 is installed | Proposed: use the installed Node 26 if Vite and the Pipecat web packages support it (checked in step 001), instead of installing a second Node |
| C9 | PLAN.md says "PC"; the machine is a laptop with a low-power U-series CPU | Not a design change, but raises the CPU speech-to-text latency risk; Step 002 measures it first. Laptop sleep must be disabled while it serves the phone (Phase 2/3). |
| C10 | Spikes D and E spend Nebius credits; the workflow forbids paid usage without authorization | Each paid step states an estimated token cost and needs an explicit OK |

---

## 4. Feasibility and technical research (SDLC stage 2)

### 4.1 Current library and model facts

Researched on 2026-12-17 by a subagent (PyPI, npm registry, GitHub, Context7, Nebius pages). The rows marked **spot-checked** were re-checked directly against PyPI / the Docling docs.

| Item | Current fact | Status |
|---|---|---|
| Pipecat | `pipecat-ai` **1.18.0** (2026-12-05), Python ≥ 3.11; extras `webrtc`, `nebius`, `whisper`, `kokoro` exist | Spot-checked |
| SmallWebRTC | `pipecat.transports.smallwebrtc.transport.SmallWebRTCTransport`, extra `webrtc` | Verified (docs) |
| Nebius in Pipecat | Built-in `NebiusLLMService` (`pipecat.services.nebius.llm`), base URL `https://api.tokenfactory.nebius.com/v1/`, reads `NEBIUS_API_KEY` | Verified (docs) |
| Whisper in Pipecat | `WhisperSTTService` (faster-whisper, CPU int8); `Model.LARGE_V3_TURBO` exists. **Default model is English-only**, so a multilingual model and language must be set. Config now uses `settings=WhisperSTTService.Settings(...)`; old constructor args are deprecated | Verified (docs) |
| Kokoro in Pipecat | `KokoroTTSService` via `kokoro-onnx` (ONNX Runtime, local, no key) | Verified (docs); CPU speed to be measured |
| Kokoro voices | Apache-2.0; 4 Hindi voices (`hf_alpha`, `hf_beta`, `hm_omega`, `hm_psi`) rated C quality | Verified (model card) |
| Long research call | `cancel_on_interruption=False` tool option, intermediate results, `timeout_secs` | Verified (docs) |
| Highlight events | `RTVIServerMessageFrame` sends custom data to the browser; not dropped on interruption | Verified (docs) |
| Web client | `@pipecat-ai/client-js` 1.19.0, `client-react` 1.12.1, `small-webrtc-transport` 1.12.0 (pins client-js ~1.19.0), `voice-ui-kit` 0.14.2 (still 0.x) | Verified (npm); **React 19 not explicitly confirmed**, checked when the web app is set up |
| Docling | **2.159.1**, Python ≥ 3.10; every item has `page_no` + `bbox`; **EPUB and PPTX are supported natively** now | Spot-checked |
| Docling OCR for scanned PDFs | Supported, engine options not yet read | Partially verified → Step 006 |
| sqlite-vec | **0.1.9**, still pre-1.0; Windows wheel `win_amd64` exists on PyPI | Spot-checked |
| Nebius catalog | OpenAI-compatible API. From the public model page (ids not yet confirmed via `/v1/models`, which needs the user's key): **still there:** `Qwen/Qwen3-30B-A3B-Instruct-2507`, `openai/gpt-oss-120b`. **Not listed anymore:** gpt-oss-20b, Llama-3.3-70B, DeepSeek-R1, DeepSeek-V3, Qwen2.5-VL-72B. **New:** DeepSeek-V4-Pro, DeepSeek-V4.1-Flash (vision), Qwen3.8-27B, Kimi-K3 / K3.1-Pro (vision), GLM-5.x, Nemotron-3.5-Super-VL. Embeddings: only Qwen3-Embedding-8B | Unverified until Step 003 lists models with the key |

**What this changes in the plan**

1. **Model candidates are out of date.** The PLAN.md candidate table has been updated to today's catalog page; final choices still come from measurement (Steps 003 and 007).
2. **Vision model:** Qwen2.5-VL-72B is gone. Candidates are now DeepSeek-V4.1-Flash, Kimi-K3.1-Pro, Nemotron-3.5-Super-VL and GLM-5.2 (Step 007).
3. **EPUB/PPTX conversion:** Docling reads them natively, but native EPUB has no page geometry, and the reader shows a PDF with boxes. Converting to PDF first keeps one viewer and matching boxes. Step 006 compares both and decides; the PLAN decision stays until then.
4. **Embeddings:** stay local (multilingual-e5-small or EmbeddingGemma), since Nebius offers only one large embedding model and local is free and phone-portable.
5. **Pipecat 1.x API style:** use the `Settings(...)` configuration style; pin `pipecat-ai==1.18.0`.

### 4.2 Main risks for this machine

| Risk | Why it matters | How it is checked | Fallback |
|---|---|---|---|
| Speech-to-text too slow on i5-1245U | large-v3-turbo on a 15 W laptop CPU may take >1 s for a short sentence, eating most of the ~2–3 s budget | Step 002 measures real-time factor and per-sentence latency for several model sizes | Smaller/distilled Whisper model, Groq free tier, or streaming partial transcripts |
| Hinglish TTS too slow on CPU | Larger Indic TTS models can be slower than real time on CPU | Step 005 measures speed and the user picks by ear | Kokoro Hindi voice live; heavy voice pre-generated on Kaggle |
| Everything on one laptop at once | Whisper + Kokoro + Docling + browser compete for 10 cores | Step 004 measures the full loop under real load | Run book prep only when no call is active |
| Remaining risks | See [PLAN.md §7](../../PLAN.md) | | |

---

## 5. Architecture and integration strategy (SDLC stage 3)

### 5.1 Architecture

The architecture is in [PLAN.md §2–3](../../PLAN.md): a Python backend (FastAPI + Pipecat + SQLite per book) on the laptop, a React web client talking over WebRTC audio + RTVI events + REST, and a book-prep batch pipeline. Following the documentation standard, `docs/architecture/*.md` files will be written **when the corresponding code exists**, not before (no fictional docs).

### 5.2 Integration boundaries

| Integration | Boundary | Error handling |
|---|---|---|
| Nebius Token Factory (LLM, vision, maybe embeddings) | One adapter + a config file mapping roles (fast, deep, prep, vision) to model ids and prices | Timeout, one retry, spoken fallback; token usage logged |
| Olostep (Phase 4) | Adapter around its REST API; pages cached by URL | Timeouts, caps, book-only fallback |
| Groq (optional STT fallback) | Swappable Pipecat STT service | Fall back to local Whisper |
| Local models (Whisper, Kokoro, Hinglish TTS, embeddings) | Pipecat services / small wrappers; models downloaded once to a cache folder | Startup check that models are present |
| Docling, LibreOffice, Calibre | Prep pipeline stage per format | Per-file error recorded in the `job` table |

### 5.3 Secrets

- Keys go in `backend/.env` (git-ignored). A committed `backend/.env.example` lists the variable names with empty values.
- **The user types the keys into `.env` themselves.** Claude never enters or prints key values.

---

## 6. Proposed roadmap (SDLC stage 4)

Phases are those of [PLAN.md §5](../../PLAN.md). Only Phase 0 is broken into steps now; each later phase gets its step list (with acceptance criteria) for approval when it starts. **Every step ends with a report, a progress update, manual test instructions and a stop for approval.**

### Phase 0: setup and spikes

| Step | What | Paid? | Needs from the user | Acceptance criteria |
|---|---|---|---|---|
| **001 Repo and toolchain** | `git init`, `.gitignore`, folder skeleton from PLAN §6, install **uv** and **ffmpeg** (winget, official packages), uv project pinned to Python 3.12 with pinned Pipecat, `.env.example`, ruff + pytest set up, `DEVELOPMENT_PROGRESS.md`, `PROJECT_DOCUMENTATION.md`, `docs/DECISIONS.md` skeleton | Free | Approve the installs | `uv run pytest` passes a smoke test; `uv run python -c "import pipecat"` works; `ruff check` clean; first commit made |
| **002 Spike: STT speed + accuracy (local)** | faster-whisper (turbo + smaller sizes, int8, CPU) and `urdu-whisper-turbo` on the user's recorded sentences; Groq free tier as a comparison only if the user adds a key | Free | ~10 recorded sentences (quiet + noisy) | Per-model latency per sentence, real-time factor and word error rate recorded in `DECISIONS.md`; a model chosen or a fallback decided |
| **003 Spike: Nebius fast-model benchmark** | List the real model ids with `/v1/models`, then 20 sample doubts through the current fast-model candidates; time to first token, quality, tokens | **Yes, small** (estimate given before running) | Nebius API key in `.env`; OK on the estimate | Numbers in `DECISIONS.md`; fast model chosen |
| **004 Spike: full voice loop** | Browser → SmallWebRTC → chosen STT → chosen Nebius model → Kokoro → browser, on localhost; measure end-of-speech → first audio and stop latency | Yes, tiny | Talk to the bot | User talks to the bot from the browser; latencies recorded; interruption works |
| **005 Spike: Hinglish voice ear test** | Same 10 Hinglish sentences through each Hinglish TTS candidate on CPU (Kaggle only if a model needs a GPU) | Free | Listen and choose | Speed per candidate recorded; user's choice recorded |
| **006 Spike: book parsing** | Docling on one text PDF, one scanned PDF, one EPUB and one PPTX (LibreOffice/Calibre installed if conversion is needed) | Free | The four sample files | Reading order and paragraph boxes checked and written up with examples |
| **007 Spike: figures with vision model** | Current Nebius vision candidates (see 4.1) on 5 real diagrams/tables | **Yes, small** | 5 figure pages; OK on the estimate | Flow order, table values and box alignment checked; fallback decided if boxes fail |
| **008 Phase 0 review** | Finalise `DECISIONS.md`, update PLAN.md if a choice changed, Phase 1 step list for approval | Free | Approve Phase 1 plan | PLAN Phase 0 "done when" is true |

Order reason: 001 is needed by everything. 002 goes first among spikes because CPU speech-to-text on this laptop is the riskiest unknown and costs nothing. 003 gives the model that 004 needs. 005–007 are independent of the voice loop.

### Phases 1–6

As in PLAN.md §5, each broken into steps when it starts.

---

## 7. QA strategy

| Layer | Tools | When |
|---|---|---|
| Python lint and format | ruff | Every step with Python code |
| Python tests | pytest (+ pytest-asyncio) | Unit tests for parsers, command rules, cache rules, answer ladder, adapters (with fake LLM/web clients); integration tests on a small sample book |
| Types | pyright (basic mode) on backend | From Phase 1 |
| Web | TypeScript `tsc`, ESLint, Vitest | From Phase 2 |
| End-to-end UI | Playwright | From Phase 2 (reader, highlight, tap-to-start, resume) |
| Spikes | Reproducible scripts in `backend/spikes/` that print measurements; results copied into `DECISIONS.md` | Phase 0 |
| Voice quality and latency | Scripted latency measurements + the user's manual test (ears and real noise) | Phases 0 and 3 |
| Security | security-guidance plugin while editing; `pip-audit` and `npm audit` before each phase ends; check that no secrets are committed | Every phase |
| Cost | Token log per session/book checked against the estimate | Every paid step |

Rule: no test is weakened or removed to make a build pass; anything not verified is listed as not verified in the step report.

---

## 8. What this step changed in the repository

| Path | Change |
|---|---|
| `docs/DEVELOPMENT_WORKFLOW.md` | Added (copied unchanged from the user's zip) |
| `docs/DOCUMENTATION_STANDARD.md` | Added (copied unchanged from the user's zip) |
| `CLAUDE.md` | Merged with the zip's `CLAUDE.md` (see C1); model/effort rule added |
| `docs/development/000-project-discovery.md` | This report |
| `DEVELOPMENT_PROGRESS.md` | Created |
| `PLAN.md` | Model candidate table updated to the current Nebius catalog (section 4.1); no decision changed |

The zip's `START_HERE_PROMPT.txt` was not copied: it was a one-time prompt, and its instructions are now in `CLAUDE.md`. `PROJECT_DOCUMENTATION.md` will be created in step 001, when there is something to install and run (the standard forbids empty documentation).

## 9. State of the product

Nothing is built. Planning and process documents are complete.

## 10. Next step and approval needed

- **Next:** Step 001, repo and toolchain.
- **Needs from the user:** approval of this plan, and of installing uv and ffmpeg via winget.

---

## Amendment 1 (2026-12-17): move heavy models off the laptop — **Approved by the user on 2026-12-17**

The sections above are kept as approved. This amendment changes Phase 0 Steps 002–008 and the compute plan. It replaced the proposal status once the user approved it the same day.

### A1.1 New requirements from the user

1. **Don't run the heavy models on the laptop CPU.** Use free GPUs and free hosted services (Kaggle, Colab, free company tiers) instead.
2. **No personal recordings for now.** Test speech-to-text on public recordings with known transcripts.

Recorded in [CONTEXT.md §2](../CONTEXT.md).

### A1.2 What the research found

Researched by two subagents. The rows marked **checked** were re-checked directly by Claude (Groq's rate-limit page, Colab FAQ, Hugging Face API, the installed Pipecat package).

| Finding | Status |
|---|---|
| **Groq** free API: `whisper-large-v3-turbo` and `whisper-large-v3`. Limits: 10 requests/min, **100 requests/day**, 1,800 audio-s/hour, 7,200 audio-s/day | Checked |
| Pipecat 1.18 has `GroqSTTService` (default model `whisper-large-v3-turbo`) | Checked |
| Groq TTS is English/Arabic only (no Hindi) | Verified (docs) |
| **Nebius** has no speech-to-text or TTS models | Verified (absence in docs) |
| **Cloudflare Workers AI** free: `whisper-large-v3-turbo`, ~214 audio-min/day; Pipecat has **no** Cloudflare service (a small custom adapter would be needed) | Pricing verified; no Pipecat module (checked) |
| **Colab free** forbids "connecting to remote proxies" and remote control such as SSH, so it cannot host a live server | Checked |
| **Kaggle** free: about 30 GPU-hours/week (T4×2 or P100), 9–12 h sessions, phone verification needed. Suited to batch jobs run as notebooks, not to a live server | Secondary sources only |
| **Hugging Face Spaces**: a free account can host 2 ZeroGPU Spaces, but callers get only ~5 GPU-min/day, so it's not usable for live speech | Verified (docs) |
| One-time credits (Deepgram $200, AssemblyAI $50, Speechmatics $100, Gladia €50, Sarvam ₹100) run out; usable for comparison, not as the daily path | Verified (pricing pages) |
| Mistral Voxtral: free plan returns HTTP 402, so it needs paid credits | Verified (docs) |
| **No free recurring cloud TTS with a Hindi/Hinglish voice was confirmed.** Azure's free F0 tier (0.5M characters/month) has hi-IN/ur-PK voices, but whether sign-up needs a card is unverified (Azure for Students may avoid it) | Unverified |
| Kokoro-82M is small (82M parameters). A third-party CPU benchmark shows ~1.6× faster than real time | Unverified for this CPU |
| Public test audio: **FLEURS** (en_us, ur_pk, hi_in; CC-BY-4.0, open) and **`addyo07/noisy-hinglish-asr`** (Hinglish code-switched + real noisy English; Apache-2.0 label, open; `hinglish_clean` 100 MB). Street/vehicle noise for mixing: **DEMAND** STRAFFIC (~119 MB) | Checked (HF API); DEMAND verified (Zenodo) |

### A1.3 Where each workload runs (proposed)

| Workload | Runs on | Why |
|---|---|---|
| Live speech-to-text | **Groq** (cloud GPU, free) | Fastest free option with Pipecat support. Only detected speech is sent, not narration, so the audio limits are ample. The **100 requests/day** limit is the real constraint (see A1.5). |
| Fallback speech-to-text | Cloudflare Workers AI Whisper (free, custom adapter), then a small local model as a last resort | Keeps working if Groq's daily limit runs out or Groq changes its free tier |
| Voice activity detection (Silero) | **Laptop**, unavoidable | ~2 MB model, under 1 ms per audio chunk. It has to be local to stop audio instantly; a network round trip would make "stop" slow. |
| LLM and vision | Nebius (cloud) | Unchanged |
| Book narration audio (Kokoro, whole book) | **Kaggle GPU**, batch | Generated once per book, then played back with zero compute |
| Book parsing (Docling, OCR), embeddings, heavy Hinglish TTS pre-generation | **Kaggle GPU**, batch | Run as Kaggle notebooks pushed from the laptop with the Kaggle API; results downloaded |
| Live TTS for short spoken answers | **Decided by test in Step 004:** Azure F0 (cloud, if usable without a card), Kokoro on CPU (82M, light), or Sarvam (one-time credit, for comparison) | No free cloud Hindi TTS is confirmed. If the cloud option fails, Kokoro is the only model left on the laptop, and it is light, not heavy. |
| Pipecat server, API, SQLite | Laptop | Light work once the models are elsewhere. Free always-on cloud servers (Oracle, Google e2-micro) need a card, so they stay out of v1. |
| Phone | **Client only** | The phone never runs models. It only sends and receives audio and shows the PDF. |

### A1.4 Revised Phase 0 steps (replaces 002–008 in §6)

| Step | What | Runs where | Paid? | Needs from the user |
|---|---|---|---|---|
| **002 Cloud STT spike** | ~30 public clips: FLEURS en_us/ur_pk/hi_in + Hinglish code-switched + real noisy English + clean clips mixed with DEMAND street noise at 20/10/5 dB. Through Groq `whisper-large-v3-turbo` and `whisper-large-v3`. Measures latency from this laptop to Groq, word/character error rate, and language handling. Audio stays in git-ignored folders. | Laptop only sends HTTP requests (no model runs locally) | Free | **Groq account + API key** in `backend/.env` |
| **003 Nebius fast-model benchmark** | Unchanged | Nebius | Small credits | Nebius key |
| **004 Live TTS test** (moved before the voice loop) | Same 10 Hinglish answer sentences through each live-TTS candidate; speed and first-audio time measured; you choose by ear | Azure / laptop CPU / Sarvam | Free | Listening to ~10 clips. Optional: Azure for Students account |
| **005 Voice loop spike** | Browser → local VAD → Groq STT → Nebius LLM → chosen TTS → browser; end-to-end latency and stop time | Laptop + clouds | Tiny credits | Talk to the bot for a few minutes (headphones) |
| **006 Book parsing spike** | Docling on a text PDF, a scanned PDF, an EPUB and a PPTX. Uses **public open-licence samples** (e.g. arXiv paper, public-domain scanned book, Project Gutenberg EPUB, sample PPTX) so it doesn't depend on your files | **Kaggle GPU** | Free | **Kaggle account** (phone-verified) **+ API token** |
| **007 Vision spike** | Nebius vision candidates on ~5 diagrams/tables from the same public samples | Nebius | Small credits | Nebius key |
| **008 Phase 0 review** | Unchanged | — | Free | Approve the Phase 1 plan |

Batch narration audio and embeddings move to Kaggle in Phase 1.

### A1.5 Risks and honest caveats

- **Groq 100 requests/day.** Each thing you say is one request (questions and commands like "next"). A heavy day with 2 sessions could reach it, and false triggers from bike noise also count. Mitigations: tune the VAD, handle "stop" locally (VAD stops audio before any STT runs), fall back to Cloudflare, then a small local model. Step 002 records the request count per test.
- **Free tiers change.** Every service sits behind a Pipecat service class or a small adapter, so swapping providers is a config change.
- **Network latency from Pakistan** to US data centres adds round-trip time to every request. Step 002 measures it.
- **Privacy:** your voice snippets go to Groq (and to Cloudflare if used), in addition to book text going to Nebius. Nothing else leaves the laptop.
- **Public clips are not your voice.** FLEURS is clean read speech, and the Hinglish set is Indian-accented. A short check with your own voice is still advised before Phase 3 (a few minutes, when you have time).
- The laptop still runs light work: the server, VAD, and possibly Kokoro for live answers.

### A1.6 Approval needed

1. This compute split and the revised Phase 0 steps.
2. Creating the free accounts is your action (Claude can't create accounts): **Groq** now (for Step 002); **Kaggle** before Step 006; optional Cloudflare and Azure for Students. Keys go into `backend/.env`, the Kaggle token into `%USERPROFILE%\.kaggle\kaggle.json`. Never paste keys into the chat.
