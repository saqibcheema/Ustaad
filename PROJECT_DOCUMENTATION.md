# Ustaad — project documentation

Repository: <https://github.com/saqibcheema/Ustaad>

The master guide to the product and its engineering. Detailed history is in the step reports under [docs/development/](docs/development/); measured choices are in [docs/DECISIONS.md](docs/DECISIONS.md).

> **Implementation status (2026-12-17):** only the toolchain exists (Step 001). Everything described under "Planned" is design, not code.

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
| Speech-to-text | faster-whisper (CPU) | Free, local | Planned (Step 002) |
| LLM / vision | Nebius Token Factory | User's credits; OpenAI-compatible | Planned (Steps 003, 007) |
| TTS | Kokoro-82M + a Hinglish voice | Free, local | Planned (Steps 004, 005) |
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

- Secrets (Nebius, Olostep, optional Groq/Hugging Face keys) live in `backend/.env`, which Git ignores. `backend/.env.example` lists the names with empty values. The user fills in `.env` themselves.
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

## 7. Step reports

| Step | Report |
|---|---|
| 000 | [Project discovery and roadmap](docs/development/000-project-discovery.md) |
| 001 | [Repo and toolchain](docs/development/001-repo-and-toolchain.md) |

## 8. Known limitations

- No product functionality yet.
- Main open risk: speech-to-text latency on the laptop CPU (i5-1245U), measured in Step 002.
