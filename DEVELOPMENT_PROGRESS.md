# Development progress

_Last updated: 2026-12-18_

| | |
|---|---|
| Current phase | PLAN.md Phase 0 (setup and spikes) |
| Latest completed step | 004 — Live TTS ear test (**approved by the user 2026-12-18**, committed and pushed) |
| Latest report | [docs/development/004-live-tts-ear-test.md](docs/development/004-live-tts-ear-test.md) |
| Repository | <https://github.com/saqibcheema/Ustaad> (public, `main`) |
| Next proposed step | 005 — Voice loop spike (Groq STT → DeepSeek Flash → Sarvam v4-flash streaming): plan first |
| Blockers | None; Step 005 plan needs the user's approval |

## Steps

| Step | Status |
|---|---|
| 000 Discovery and roadmap | Approved 2026-12-17 |
| 001 Repo and toolchain | Done, verified, committed and pushed |
| 002 Cloud STT spike | Approved 2026-12-17, committed and pushed. Groq `whisper-large-v3-turbo` chosen (median 0.52 s) |
| 003 Nebius fast-model benchmark | **Approved 2026-12-17**, committed and pushed. Chosen: DeepSeek-V4.1-Flash-1017 with thinking off (first spoken text 0.67 s median, judge 4.83/5, ~$0.00026 per answer); fallback gpt-oss-120b; deep model tentatively DeepSeek-V4-Pro. ≈383 requests, ≈ $0.32 of the $1.00 cap |
| 004 Live TTS ear test | **Approved 2026-12-18.** User's blind ratings: Sarvam v3 5.0, v4-flash 4.9; Kokoro and Piper 1.6–2.5. Chosen: Sarvam `bulbul:v4-flash`, fallback `bulbul:v3`, free backup KittenTTS 2 Mini `Arjun`; Kokoro, Chatterbox, Indic-Mio rejected |
| 005 Voice loop spike | Pending (needs 002, 003, 004) |
| 006 Book parsing spike (Kaggle GPU) | Pending; Kaggle account and token are ready |
| 007 Vision spike | Pending; `NEBIUS_API_KEY` is now set |
| 008 Phase 0 review | Pending |

## Test and build status (2026-12-18, in `backend/`)

| Check | Result |
|---|---|
| `uv run pytest -q` | 75 passed |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check .` | 21 files already formatted |
| LLM benchmark plan, after the run | 0 requests to send (everything cached) |
| Real LLM benchmark | 8 smoke + 300 fast + 15 deep + 25 judge, 0 errors; 25 earlier judge calls failed (thinking used all tokens) and were fixed |

## Environment

Required and optional tools, per step: [docs/PREREQUISITES.md](docs/PREREQUISITES.md). `NEBIUS_API_KEY` is set (checked as set/empty only).

## Known risks

- LLM judge is from the same family (DeepSeek) as the chosen fast model; possible self-preference, partly checked by reading. The user has not yet judged the Roman Urdu style.
- Thinking must stay off for live answers; GLM-5.3-Flash cannot switch it off on Nebius, gpt-oss only goes down to "low".
- The tool's "cumulative across cache" spend does not include failed requests or one-off probes (≈ $0.13 in this step).
- Groq free tier: 100 requests/day per model; 429 handling not verified for Groq or Nebius.
- Cloudflare STT fallback is slow (median 2.46 s).
- Noise and wind not tested on a real phone microphone.
- Live voice depends on one cloud vendor (Sarvam): free credit ≈ ₹87 left (≈ 100 answers); recharge is the user's decision; if Sarvam fails the tutor falls back to KittenTTS Arjun, then text. Sarvam's website is geo-blocked in Pakistan (API works).
- Sarvam streaming (WebSocket) latency not measured yet (Step 005).
- Full list: report 000 §4.2 and PLAN.md §7.
