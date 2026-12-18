# Ustaad: project memory for Claude

Read this first in every session. The product plan is in [PLAN.md](PLAN.md); every requirement, decision and answer from the planning conversation is in [docs/CONTEXT.md](docs/CONTEXT.md). Don't make the user explain things again that are written there.

## Mandatory instruction files

These are the project's operating instructions, not suggestions. Read and follow both before any implementation change:

- @docs/DEVELOPMENT_WORKFLOW.md
- @docs/DOCUMENTATION_STANDARD.md

## Session-start requirements

At the beginning of every new session:

1. Read this file and both instruction files above.
2. Read `DEVELOPMENT_PROGRESS.md`, then sections 9–10 of the latest report in `docs/development/`. Open other sections, older reports or `docs/CONTEXT.md` only when the task needs them (user rule 2026-12-17: don't waste tokens).
3. Inspect the code and Git state before assuming what is or isn't implemented.
4. Identify the last verified milestone, unfinished work, known issues and the next approved task.
5. If the next task is unclear, ask the user rather than guessing.

## Non-negotiable working rules

- Follow the approved roadmap one step at a time. **No implementation before the user approves the plan.**
- After each step: run checks, write the step report, update `DEVELOPMENT_PROGRESS.md` and `PROJECT_DOCUMENTATION.md`, give manual test instructions, then **stop and wait for approval**. Never proceed past an approval gate based on silence.
- Never claim tests, integrations or features work unless verified. Never invent output.
- Preserve working code; change only what is justified.
- Use connectors, plugins, tools and agents only when relevant and actually available; verify their capabilities first.
- No paid usage (Nebius, Olostep), deployment, publishing or irreversible action without the user's explicit OK for that step.
- If instructions conflict with repository reality, explain the conflict and propose a safe resolution before consequential changes.
- If a requirement here conflicts with something the user says now, the user's latest word wins; update this file and `docs/CONTEXT.md`.

## Model and effort per task (user rule, 2026-12-17)

When delegating work to subagents, pick the model and effort by the task's complexity:

| Task kind | Model | Effort |
|---|---|---|
| Mechanical: env checks, file listing, running a known command, simple edits, formatting | Haiku | low |
| Moderate: docs/library research, routine feature code, writing tests, step reports | Sonnet | medium |
| Hard: architecture, tricky debugging, real-time voice pipeline, cache/interruption logic, security review, final reviews | Opus | high |

Give each agent a bounded task, clear expected output and the context it needs. Review and verify agent output before using it. Never let two agents edit the same files at once.

## Who you're working with

- A Pakistani student and developer. Talk in a Roman Urdu + English mix, with technical terms in English. Repository documentation is written in clear English (per the documentation standard).
- Give a reason for every technology choice. Ask the user to confirm decisions that are theirs (use the question tool with options).
- Wants to **learn how it was built**: step reports must explain the technology and code, not just list changes.
- **Budget is zero.** Only paid resources: **Nebius Token Factory credits** (LLMs, embeddings, vision), **Olostep credits** (web search/scrape) and **Sarvam credit** (live TTS; ₹100 sign-up credit, recharge only with the user's OK). Everything else must be free or open source.
- **Hardware:** PC with 32 GB DDR4 RAM and an NVIDIA GPU with only 2 GB VRAM (treat as CPU-only). Free Kaggle/Colab GPUs for batch jobs.
- **Skills:** confident in Kotlin (Android); knows Flutter/Dart; backend in Python.

## The product in one paragraph

Ustaad (working name): an audiobook for any book (text PDF, scanned PDF, EPUB, PPTX) that turns into a tutor on a live voice call the moment you speak. Made for learning from books (marketing, self-learning, technical) while eating or riding a bike. Default narration is the book's original English; explanations use English technical terms with a light Roman Urdu touch. The PDF is highlighted where it's reading and red dots point at diagram steps while the voice explains them. It answers doubts from the book (RAG) and the web, does deep research in the background without going silent, can be stopped instantly and told to start from any paragraph, and caches everything so LLM credits are spent only when needed.

## Status

See `DEVELOPMENT_PROGRESS.md` for the live status. Summary as of 2026-12-17:

- Roadmap approved (report 000) with Amendment 1 (heavy models off the laptop). Steps 001 (repo/toolchain) and 002 (cloud STT spike) approved, committed and pushed.
- Step 003 (Nebius fast-model benchmark) **approved 2026-12-17**, committed and pushed (report 003; ≈ $0.32 spent of a $1 cap). Live LLM: DeepSeek-V4.1-Flash-1017 with `reasoning_effort: "none"`. Step 004 (live TTS ear test) done, **awaiting approval**: live voice Sarvam `bulbul:v4-flash`, fallback `bulbul:v3`; Kokoro is forbidden; KittenTTS 2 Mini `Arjun` is the free backup voice. **Step 004 approved 2026-12-18. Next: Step 005 voice loop** (plan first). Run backend commands from `backend/`, never the repo root.
- Commits and pushes are mechanical: delegate them to a Haiku subagent at low effort (user rule, 2026-12-17).
- Public GitHub repo: `https://github.com/saqibcheema/Ustaad` (remote `origin`, HTTPS; no SSH key on this machine; `gh` is signed in as saqibcheema). Commit identity is repo-local: Saqib Cheema with the GitHub no-reply email. The repo is public: never commit secrets.
- Claude Code setup: plugins superpowers, frontend-design, security-guidance, context7 (user scope); Playwright MCP (user scope); Context7 MCP connected (API-key server `context7-key`). ECC plugin uninstalled. The user's Chrome has the **Claude in Chrome** extension (signed in) for account/web tasks.

## Working setup (so a new session doesn't rediscover it)

- **Keys** live only in the git-ignored `backend/.env` (names in `backend/.env.example`): `GROQ_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `KAGGLE_API_TOKEN`, `NEBIUS_API_KEY`, `SARVAM_API_KEY` are set and verified; `ELEVENLABS_API_KEY` is empty; `OLOSTEP_API_KEY`, `HF_TOKEN` are empty. Never print, read out or commit values; check only set/empty.
- **uv in Claude's shell** is not on PATH: use `"$LOCALAPPDATA/Microsoft/WinGet/Packages/astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe/uv.exe"` and run from `backend/`. The user's own terminals have `uv` on PATH.
- **Accounts:** Groq, Cloudflare Workers AI and Kaggle (`saqibcheema981`, phone-verified) exist. Azure was dropped by the user. Kaggle CLI 2.2.5 needs `uv tool run --from "kaggle>=1.8" --with six kaggle ...`.
- **Browser work:** use Claude in Chrome. The user signs in and does passwords, phone/email codes and terms; Claude fills only non-secret fields and never reads key values off the screen.
- **Free API usage** (Groq, Cloudflare) inside an approved step needs no extra OK; record request counts. Groq allows 100 requests/day per model.

## Key decisions (reasons in PLAN.md section 1)

| Area | Decision |
|---|---|
| v1 scope | Only the user, online first; offline later |
| Voice framework | Pipecat (Python), `SmallWebRTCTransport`, Tailscale to reach the PC from the phone |
| LLM | Nebius open models. **Measured in Step 003:** live answers DeepSeek-V4.1-Flash-1017 with thinking off (median 0.67 s to first spoken text), fallback gpt-oss-120b (`reasoning_effort: "low"`); deep model tentatively DeepSeek-V4-Pro. Thinking must stay off for live answers |
| Compute split (Amendment 1) | **No heavy models on the laptop CPU.** Live STT on Groq (free); LLM/vision on Nebius; batch jobs (Docling, narration audio, embeddings) as Kaggle GPU notebooks; laptop runs only the server, API, DB and VAD; the phone is a client only |
| Speech-to-text | **Measured in Step 002:** Groq `whisper-large-v3-turbo`, auto language, no prompt (median 0.52 s); fallbacks Groq `whisper-large-v3`, then Cloudflare Workers AI turbo (median 2.46 s), then a small local model |
| TTS | **Live answers (Step 004, user's blind ear test):** Sarvam `bulbul:v4-flash` (4.9/5), fallback `bulbul:v3` (5.0/5); **no Kokoro**; free backup voice KittenTTS 2 Mini `Arjun` (local CPU, speed 1.25–1.5); if all fail, show text. TTS text: Hindi words in Devanagari, English terms in Latin. Sarvam API works from Pakistan without VPN (website geo-blocked). English book narration voice is still an open question (PLAN said Kokoro on Kaggle) |
| Test audio | Public datasets (FLEURS, Hinglish code-switched set, DEMAND noise), not the user's recordings, until the user has time |
| Default narration mode | Original English (no LLM needed for narration) |
| Book parsing | Docling (reads EPUB/PPTX natively now; converting to PDF first is kept for the PDF viewer until Step 006 decides); a Nebius vision model for figures/tables, chosen in Step 007 (Qwen2.5-VL is no longer in the catalog) |
| Database | SQLite (tables + JSON columns) + sqlite-vec + FTS5, one file per book; PostgreSQL only if it becomes a multi-user product |
| Backend | FastAPI + SQLModel + asyncio jobs |
| Web frontend | Vite + React 19 + TSX + Tailwind 4 + shadcn/ui + Pipecat UI + react-pdf |
| Android (Phase 6) | Kotlin + Jetpack Compose + Pipecat official Android SDK |
| Web research | Olostep + book RAG, parallel, overview-first |

## How the two plans fit together

- **PLAN.md phases (0–6)** are the product roadmap. **DEVELOPMENT_WORKFLOW.md stages** are the engineering process applied to every step. To avoid confusion, call the workflow's items "SDLC stages" and PLAN.md's items "Phases".
- Each PLAN.md phase is split into numbered **steps**; every step gets its own report `docs/development/NNN-<step>.md` and its own approval gate.
- Measured model/voice/STT results and final choices go in `docs/DECISIONS.md` (the step report links to it).

## Documentation map

| File | Purpose |
|---|---|
| `PLAN.md` | Product roadmap and design decisions |
| `docs/CONTEXT.md` | Every requirement and answer from planning |
| `docs/DEVELOPMENT_WORKFLOW.md` | SDLC process (mandatory) |
| `docs/DOCUMENTATION_STANDARD.md` | Report format (mandatory) |
| `docs/development/NNN-*.md` | One chronological report per step |
| `docs/DECISIONS.md` | Measured benchmark results and final model/voice choices |
| `docs/PREREQUISITES.md` | Required/optional tools and inputs per step, current state, known gotchas (keep it updated) |
| `docs/architecture/*.md` | Only the architecture docs the real product needs |
| `DEVELOPMENT_PROGRESS.md` | Live status tracker |
| `PROJECT_DOCUMENTATION.md` | Master product and engineering guide |
