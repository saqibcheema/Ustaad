# Development progress

_Last updated: 2026-12-17_

| | |
|---|---|
| Current phase | PLAN.md Phase 0 (setup and spikes) |
| Latest completed step | 002 — cloud speech-to-text spike (**approved by the user 2026-12-17**, committed and pushed) |
| Latest report | [docs/development/002-cloud-stt-spike.md](docs/development/002-cloud-stt-spike.md) |
| Repository | <https://github.com/saqibcheema/Ustaad> (public, `main`) |
| Next proposed step | 003 — Nebius fast-model benchmark: present the plan and a credit estimate first; no paid call before the user's OK |
| Blockers | `NEBIUS_API_KEY` in `backend/.env` (Steps 003, 005, 007) and the user's OK on the Step 003 credit estimate before any paid call. Groq, Cloudflare and Kaggle are set up (Kaggle token verified for Step 006) |

## Steps

| Step | Status |
|---|---|
| 000 Discovery and roadmap | Approved 2026-12-17 |
| 001 Repo and toolchain | Done, verified, committed and pushed |
| 002 Cloud STT spike | **Approved 2026-12-17**, committed and pushed. Groq `whisper-large-v3-turbo` chosen (median 0.52 s); Groq large-v3 and Cloudflare turbo are fallbacks. 146 real requests, 0 errors |
| 003 Nebius fast-model benchmark | Proposed next; needs `NEBIUS_API_KEY` and OK on a credit estimate |
| 004 Live TTS ear test | Pending; candidates are Kokoro (CPU) and Sarvam (Azure dropped by the user) |
| 005 Voice loop spike | Pending (needs 002, 003, 004) |
| 006 Book parsing spike (Kaggle GPU) | Pending; Kaggle account and token are ready |
| 007 Vision spike | Pending; needs `NEBIUS_API_KEY` |
| 008 Phase 0 review | Pending |

## Test and build status (2026-12-17, in `backend/`)

| Check | Result |
|---|---|
| `uv run pytest -q` | 20 passed |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check .` | 10 files already formatted |
| Benchmark dry-run, second run | Sends 0 requests (cache works) |
| Real benchmark | 146 requests (Groq 90, Cloudflare 56), 0 errors |

## Environment

Required and optional tools, per step: [docs/PREREQUISITES.md](docs/PREREQUISITES.md). Current blocker: `NEBIUS_API_KEY` (Steps 003, 005, 007).

## Known risks

- Groq free tier: 100 requests/day per model (turbo used 56 and large-v3 34 in this step's run). Real 429 handling and whether per-model limits are independent are not verified.
- Cloudflare fallback is slow: median 2.46 s, p90 5.51 s, max 10.19 s.
- Noise and wind were not tested on a real phone microphone; real distant-mic audio gave about 50% WER.
- Transcript script mixes (Urdu, Devanagari, Roman) in the same output; Hinglish references are Devanagari, so Hinglish scores overstate errors.
- Small sample sizes (4 to 8 clips per group).
- Nebius model ids differ from the original plan; confirmed in Step 003.
- Hinglish TTS speed on CPU (Steps 004 and 005).
- Full list: report 000 §4.2 and PLAN.md §7.
