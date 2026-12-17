# Development progress

_Last updated: 2026-12-17_

| | |
|---|---|
| Current phase | PLAN.md Phase 0 (setup and spikes) |
| Latest completed step | 001 — repo and toolchain |
| Latest report | [docs/development/001-repo-and-toolchain.md](docs/development/001-repo-and-toolchain.md) |
| Repository | <https://github.com/saqibcheema/Ustaad> (public, `main`) |
| Waiting on | User: free Groq API key in `backend/.env` (for the real Step 002 run) |
| In progress | 002 — cloud speech-to-text spike on public recordings (Groq, free); Amendment 1 approved 2026-12-17 |

## Steps

| Step | Status |
|---|---|
| 000 Discovery and roadmap | Approved 2026-12-17 |
| 001 Repo and toolchain | Done, verified, committed and pushed |
| 002 Cloud STT spike | **In progress**: benchmark code being built; real run needs `GROQ_API_KEY` |
| 003 Nebius fast-model benchmark | Pending; needs `NEBIUS_API_KEY` |
| 004 Live TTS ear test | Pending |
| 005 Voice loop spike | Pending (needs 002, 003, 004) |
| 006 Book parsing spike (Kaggle GPU) | Pending; needs a phone-verified Kaggle account + API token |
| 007 Vision spike | Pending; needs `NEBIUS_API_KEY` |
| 008 Phase 0 review | Pending |

## Test and build status (2026-12-17, in `backend/`)

| Check | Result |
|---|---|
| `uv run pytest` | 3 passed |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check .` | 2 files already formatted |
| `uv lock --check` | Lockfile in sync (53 packages) |
| `pip-audit` (via `uv tool run`) | No known vulnerabilities |
| Smoke test on version drift (scratch copy) | Fails as intended |

## Environment

Required and optional tools, per step: [docs/PREREQUISITES.md](docs/PREREQUISITES.md). Current blockers: `GROQ_API_KEY` (Step 002), `NEBIUS_API_KEY` (Steps 003, 005, 007), Kaggle account + token (Step 006).

## Known risks

- Groq free tier: 100 speech-to-text requests/day; network latency from Pakistan (measured in Step 002).
- Nebius model ids differ from the original plan; confirmed in Step 003.
- Hinglish TTS speed on CPU (Step 005).
- Full list: report 000 §4.2 and PLAN.md §7.
