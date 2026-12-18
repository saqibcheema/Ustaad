# Ustaad — project documentation

Repository: <https://github.com/saqibcheema/Ustaad>

The master guide to the product and its engineering. Detailed history is in the step reports under [docs/development/](docs/development/); measured choices are in [docs/DECISIONS.md](docs/DECISIONS.md).

> **Implementation status (2026-12-17):** the toolchain (Step 001) and a measured speech-to-text benchmark (Step 002, spike code only) exist. There is no product code yet. Everything described under "Planned" is design, not code.

## 1. Product

**Purpose.** Turn any book (text PDF, scanned PDF, EPUB, PPTX) into an audiobook that becomes a live voice tutor the moment you speak. Made for learning while eating or riding a bike, with explanations in English plus a light Roman Urdu touch.

**User (v1).** One person, on a laptop and a phone. No accounts.

**Major workflows (planned).**

1. **Prepare a book:** upload, parse, analyse figures, write notes/glossary/likely doubts, embed, pre-generate narration audio. Done once per book.
2. **Listen:** narration with paragraph highlight and red dots on diagram steps; tap any paragraph to start there; resume where you left off.
3. **Tutor call:** interrupt by voice; get a short answer from the cheapest source that works (cache → glossary → retrieval + fast model → deep model); narration resumes at the same sentence.
4. **Deep research:** a background job over the book and the web, with an immediate spoken overview and a sourced report later.

Full requirements: [docs/CONTEXT.md](docs/CONTEXT.md). Full design: [PLAN.md](PLAN.md).

## 2. Architecture (planned)

A Python backend on the laptop (FastAPI + Pipecat voice pipeline + one SQLite file per book) and a React web client connected by WebRTC audio, RTVI events (highlight/dot messages) and REST. Diagram and component responsibilities: [PLAN.md §2](PLAN.md). Architecture documents in `docs/architecture/` are written when the matching code exists.

## 3. Technology stack

| Layer | Technology | Why | Status |
|---|---|---|---|
| Python runtime | Python 3.12 via uv | Reproducible venv and lockfile; ML/audio wheels support 3.12 | **In use** |
| Voice pipeline | Pipecat 1.18.0 | Open-source, self-hosted, swappable STT/LLM/TTS, built-in interruption handling | Installed (base only) |
| Lint / tests | ruff, pytest | Fast, standard | **In use** |
| Speech-to-text | Groq `whisper-large-v3-turbo` (fallbacks: Groq `whisper-large-v3`, then Cloudflare Workers AI Whisper turbo) | Free; measured median 0.52 s from this laptop, versus 2.46 s on Cloudflare. No model runs on the laptop | **Chosen (Step 002)**; pipeline integration in Step 005 |
| LLM / vision | Nebius Token Factory | User's credits; OpenAI-compatible | Live LLM measured in Step 003 (DeepSeek-V4.1-Flash, thinking off; fallback gpt-oss-120b); vision in Step 007 |
| TTS (live answers) | Sarvam `bulbul:v4-flash`, fallback `bulbul:v3`, free backup KittenTTS 2 Mini `Arjun` | User's blind ear test: 4.9 and 5.0 of 5 vs ≤ 2.5 for free local voices (Kokoro, Piper) | Chosen in Step 004; wired in Step 005 |
| Book parsing | Docling | Layout, reading order, OCR, positions | Planned (Step 006) |
| Storage | SQLite + sqlite-vec + FTS5 | One file per book, no server | Planned (Phase 1) |
| Web app | Vite + React 19 + TSX + Tailwind 4 + shadcn/ui + Pipecat client | Pipecat's official web client | Planned (Phase 2) |
| Android | Kotlin + Compose + Pipecat Android SDK | Official SDK, background audio | Planned (Phase 6) |

Reasons in depth: [PLAN.md §1](PLAN.md) and [docs/DECISIONS.md](docs/DECISIONS.md).

## 4. Repository layout

```text
.gitignore            secrets, venvs, caches, book data and models stay out of Git
CLAUDE.md             instructions for Claude Code sessions
PLAN.md               product roadmap and design
DEVELOPMENT_PROGRESS.md
PROJECT_DOCUMENTATION.md
backend/
  pyproject.toml      Python project: dependencies, ruff and pytest settings
  uv.lock             exact versions of every installed package
  .python-version     3.12
  .env.example        names of the secret settings (copy to .env)
  src/ustaad/         the application package
  tests/              pytest tests
docs/
  CONTEXT.md, DECISIONS.md, DEVELOPMENT_WORKFLOW.md, DOCUMENTATION_STANDARD.md
  development/        one report per step
```

## 5. Configuration and security

- Secrets (Nebius, Olostep, Groq, Cloudflare account id and token, Kaggle token, optional Hugging Face token) live in `backend/.env`, which Git ignores. `backend/.env.example` lists the names with empty values. The user fills in `.env` themselves.
- Planned: the backend listens only on `127.0.0.1` (and later the Tailscale interface), never on the open internet.

## 6. How to install, run and test

Prerequisites: Windows with **uv** and **ffmpeg** on PATH, **Git**, **Node 26** (for the web app later). The full list, with what each later step needs, is in [docs/PREREQUISITES.md](docs/PREREQUISITES.md).

```powershell
cd backend
uv sync                 # creates .venv with Python 3.12 and installs the locked dependencies
uv run pytest           # runs the tests
uv run ruff check .     # lint
uv run ruff format --check .   # formatting check
```

There is no app to run yet.

### Speech-to-text benchmark (Step 002, spike code in `backend/spikes/stt/`)

Run from `backend/` (the `spikes` dependency group is installed by default; use the full path to `uv` if it is not on PATH):

```powershell
uv run python -m spikes.stt.fetch_data            # download the 34 public clips (~18 MB), safe to repeat
uv run python -m spikes.stt.groq_bench --dry-run  # no network, fake transcriber, separate output files
uv run python -m spikes.stt.groq_bench [--providers groq,cloudflare] [--max-requests N]   # real run; cached requests are never re-sent
```

Real runs need `GROQ_API_KEY` (Groq) and `CLOUDFLARE_ACCOUNT_ID` plus `CLOUDFLARE_API_TOKEN` (Cloudflare) in `backend/.env`. Audio and results are git-ignored (`backend/spikes/inputs/`, `backend/spikes/outputs/`); the summary is `backend/spikes/outputs/stt/summary.md`. Results and choices: [docs/DECISIONS.md](docs/DECISIONS.md); explanation: [report 002](docs/development/002-cloud-stt-spike.md).

### LLM benchmark (Step 003, spike code in `backend/spikes/llm/`)

Run from `backend/`. Real runs use paid Nebius credits and need `NEBIUS_API_KEY` in `backend/.env`:

```powershell
uv run python -m spikes.llm.list_models                    # free: model ids and prices (no tokens used)
uv run python -m spikes.llm.nebius_bench                   # prints the plan and worst-case cost; sends nothing
uv run python -m spikes.llm.nebius_bench --dry-run         # fake streamer, no key, no network
uv run python -m spikes.llm.nebius_bench --confirm-paid [--phase smoke|fast|deep|judge] [--max-usd 1.00]
```

`--max-usd` is a hard cap that includes money already recorded in the cache; cached answers are never re-sent. Results: `backend/spikes/outputs/llm/summary.md` (git-ignored). Choices: [docs/DECISIONS.md](docs/DECISIONS.md); explanation: [report 003](docs/development/003-nebius-fast-model-benchmark.md).

## 7. Step reports

| Step | Report |
|---|---|
| 000 | [Project discovery and roadmap](docs/development/000-project-discovery.md) |
| 001 | [Repo and toolchain](docs/development/001-repo-and-toolchain.md) |
| 002 | [Cloud speech-to-text spike](docs/development/002-cloud-stt-spike.md) |
| 003 | [Nebius fast-model benchmark](docs/development/003-nebius-fast-model-benchmark.md) |
| 004 | [Live TTS ear test](docs/development/004-live-tts-ear-test.md) |

## 8. Known limitations

- No product functionality yet.
- Speech-to-text now runs in the cloud (Step 002 measured it). Remaining risks: Groq's free limit of 100 requests per day per model, a slow Cloudflare fallback (median 2.46 s), and noise on a real phone microphone not yet tested.
- The live LLM is chosen by measurement (Step 003: DeepSeek-V4.1-Flash with thinking off, gpt-oss-120b as fallback), but the quality judge is from the same model family as the winner and the user has not yet judged the Roman Urdu style.
