# Development progress

_Last updated: 2026-12-17_

| | |
|---|---|
| Current phase | PLAN.md Phase 0 (setup and spikes) |
| Latest completed step | 001 — repo and toolchain |
| Latest report | [docs/development/001-repo-and-toolchain.md](docs/development/001-repo-and-toolchain.md) |
| Repository | <https://github.com/saqibcheema/Ustaad> (public, `main`) |
| Waiting on | User: approval of [Amendment 1](docs/development/000-project-discovery.md) (heavy models off the laptop; public test audio); a free Groq API key for Step 002 |
| Next proposed step | 002 — cloud speech-to-text spike on public recordings (Groq, free) |

## Steps

| Step | Status |
|---|---|
| 000 Discovery and roadmap | Approved 2026-12-17 |
| 001 Repo and toolchain | Done, verified, committed and pushed |
| 002 STT spike | Pending (needs ~10 recorded sentences from the user) |
| 003 Nebius fast-model benchmark | Pending; **blocked** until the user adds `NEBIUS_API_KEY` to `backend/.env` |
| 004 Voice loop spike | Pending (needs 002, 003) |
| 005 Hinglish voice ear test | Pending |
| 006 Book parsing spike | Pending (needs 4 sample files) |
| 007 Vision spike | Pending; needs the Nebius key and 5 figure pages |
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

Required and optional tools, per step: [docs/PREREQUISITES.md](docs/PREREQUISITES.md). Current blockers: recordings for Step 002; `NEBIUS_API_KEY` in `backend/.env` for Steps 003, 004 and 007.

## Known risks

- CPU speech-to-text latency on the laptop's i5-1245U (measured in Step 002).
- Nebius model ids differ from the original plan; confirmed in Step 003.
- Hinglish TTS speed on CPU (Step 005).
- Full list: report 000 §4.2 and PLAN.md §7.
