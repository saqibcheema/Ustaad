# Decisions log

Measured results and final technical choices. Each entry says what was decided, why, the evidence, and which step report has the details. Product-level decisions made during planning are in [PLAN.md §1](../PLAN.md); this file records what was decided or measured while building.

## Toolchain (Step 001, 2026-12-17)

| Decision | Choice | Why | Evidence |
|---|---|---|---|
| Python version for the backend | **3.12** (pinned in `backend/.python-version` and `requires-python`) | PLAN.md choice; Pipecat needs ≥ 3.11 and Docling ≥ 3.10. 3.14 is the machine default but many audio/ML wheels (onnxruntime, ctranslate2) lag behind new Python releases | Report [000 §4.1](development/000-project-discovery.md) |
| Python package manager | **uv** | One tool for venv + Python version + lockfile; much faster than pip; `uv.lock` makes installs reproducible | — |
| Pipecat version | **`pipecat-ai==1.18.0`** (exact pin) | Pipecat changes its API between releases (1.x deprecations, 2.0 removals announced); upgrade deliberately, never by accident | PyPI, 2026-12-17 |
| Node.js version | **Use the installed Node 26** instead of installing Node 22 | Vite 8.4.4 requires `^20.19.0 \|\| >=22.12.0`, so Node 26 qualifies; a second Node install adds nothing | `npm view vite engines` |
| Backend layout | `backend/src/ustaad/` as one package; subpackages (`app`, `prep`, `tutor`, `research`, `store`) added when their phase starts | A single top-level name avoids clashes with generic names like `app` or `store`; the `src/` layout makes tests import the installed package, not loose files | [001 report](development/001-repo-and-toolchain.md) |
| Lint / format | **ruff** | One fast tool for lint and format | — |
| Tests | **pytest** | Python standard; async support (`pytest-asyncio`) added when async code arrives | — |

## Compute split (Amendment 1, approved 2026-12-17)

| Decision | Choice | Why | Evidence |
|---|---|---|---|
| Where heavy models run | Not on the laptop. Live STT → Groq free tier; LLM/vision → Nebius; batch (Docling, narration, embeddings) → Kaggle GPU notebooks | User requirement; the i5-1245U is a low-power CPU; free notebooks can't host a live server (Colab forbids remote proxies) | [000 Amendment 1](development/000-project-discovery.md) |
| What stays local | Silero VAD (~2 MB), the Pipecat server, API, SQLite; possibly Kokoro (82M) for live answers if no free cloud Hindi TTS works | "Stop" must act without a network round trip | Same |
| Test audio | Public datasets with transcripts instead of the user's recordings | User has no time to record now | Same |

Sections for speech-to-text, the fast LLM, voice-loop latency, the Hinglish voice, book parsing and the vision model are added when Steps 002–007 measure them.
