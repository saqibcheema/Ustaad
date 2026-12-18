# Prerequisites and environment check

What the project needs on this machine, when it is needed, and its current state. **Required** means the step cannot be done without it. Checked on 2026-12-17 from a fresh PATH (as a new terminal would see it). Update this file whenever something is installed or a new requirement appears.

## 1. Already in place (no action needed)

| Item | Version / state | Used for |
|---|---|---|
| Git | 2.56.1 | Version control |
| GitHub CLI (`gh`) | 2.106.0, signed in as `saqibcheema`, `repo` scope | Pushing over HTTPS |
| uv | 0.13.16, on PATH | Python project, venv, lockfile |
| ffmpeg | 9.1 full build, on PATH | Audio decode/encode (Whisper input, Opus narration) |
| Python 3.12 | 3.12.8 | Backend runtime (uv picks it via `backend/.python-version`) |
| Node.js / npm | 26.14.0 / 11.21.3 | Web app (Phase 2); Vite needs ≥ 22.12 |
| Visual C++ 2015+ x64 runtime | 14.51 | Needed by native wheels (onnxruntime, ctranslate2, torch) |
| Windows long paths | Enabled | Deep `node_modules` / site-packages paths |
| Disk / RAM | 328 GB free / 32 GB | Models and book packs |
| Repo commit identity | Set for this repo only (Saqib Cheema, GitHub no-reply email) | Commits in this repo |
| Windows wheels for all planned Python packages | Confirmed: all 156 packages of `pipecat-ai[whisper,kokoro,nebius,webrtc]` + `docling` + `sqlite-vec` resolve for Windows / Python 3.12 using ready-made wheels (only `docopt`, pure Python, builds from source automatically) | No compiler or Visual Studio needed |

## 2. Required, by step

Revised by Amendment 1 (2026-12-17): heavy models run on free cloud services and Kaggle, and tests use public audio and sample files, so no recordings or personal files are needed. **Creating accounts and copying keys is the user's action**; Claude can open the pages.

| Needed for | Item | Required? | State | What to do |
|---|---|---|---|---|
| **Step 002** (cloud STT) | Free **Groq** account + `GROQ_API_KEY` in `backend/.env` | **Required** | **Done 2026-12-17** (key `ustaad-dev`, no expiry; verified by the real benchmark run) | — |
| Step 002 | Public test audio (FLEURS, Hinglish code-switched set, DEMAND noise), ~250 MB | Required | Downloaded by the Step 002 script into git-ignored `backend/spikes/inputs/` | Nothing |
| **Step 003, 005, 007** | `NEBIUS_API_KEY` in `backend/.env` | Required | **Set** (2026-12-17, verified by a free `GET /v1/models` call) | Paid usage: every real run needs the user's OK on a credit estimate. Live answers need `reasoning_effort: "none"` (gpt-oss: `"low"`), see report 003 |
| **Step 004** (live TTS) | Ears: listen to ~10 short clips and pick | Required | **Done 2026-12-18** | — |
| Step 004+ | Sarvam account + `SARVAM_API_KEY` in `backend/.env` | Required (live voice) | **Set** (₹100 sign-up credit) | Sarvam's website is geo-blocked in Pakistan: the user signs in through an India VPN; the API works without a VPN |
| Step 004 | `ELEVENLABS_API_KEY` | Optional | Not set (not tested) | — |
| Step 004 | ~~Azure for Students account~~ | **Dropped 2026-12-17** (user's decision) | — | Live-TTS candidates are now Kokoro (CPU) and Sarvam. Note: Azure for Students needs no card, but academic verification was not completed. |
| **Step 005** (voice loop) | Browser with mic (Edge or Chrome) + **headphones** | Required | Edge built in | Headphones stop the bot hearing itself |
| **Step 006** (parsing) | Free **Kaggle** account, **phone-verified** (needed for GPU and internet in notebooks), and `KAGGLE_API_TOKEN` in `backend/.env` | **Required** | **Done 2026-12-17**: account `saqibcheema981`, phone verified (by the user), token `ustaad-batch` checked with Kaggle CLI 2.2.5 (a fake token fails, the real one resolves the username) | The new-style token (`KGAT_...`) is read from the `KAGGLE_API_TOKEN` environment variable; the old `kaggle.json` file is not used |
| Fallback STT | Free **Cloudflare** account + `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` (Workers AI Read/Edit) in `backend/.env` | Optional (backup when Groq's 100 requests/day run out) | **Done 2026-12-17**: token `ustaad-stt-fallback` verified active; `@cf/openai/whisper-large-v3-turbo` is available on the account | — |
| **Phase 2/3** (phone) | Tailscale on the laptop and the phone (free personal plan) | **Required** for phone use | Not installed | Installed when Phase 2/3 starts. The laptop must not sleep while serving the phone. |
| **Phase 4** (deep research) | `OLOSTEP_API_KEY` in `backend/.env` | **Required** | Not set | Add when Phase 4 starts. The Olostep connector in Claude's session can't be used by the app. |
| **Phase 6** (Android) | Android Studio + JDK | **Required** | Not checked | Checked when Phase 6 starts. |

## 3. Optional (nice to have)

| Item | Why it helps | State | How |
|---|---|---|---|
| Let Git use the `gh` login | Your own `git push` from a terminal won't ask you to sign in again (today the Windows credential manager may open a browser once) | Not set | `gh auth setup-git` (changes your global Git config) |
| Global Git name/email | Only needed for **other** repos; this repo already has its own | Not set | `git config --global user.name "..."` and `git config --global user.email "..."` |
| Windows Developer Mode | Lets the Hugging Face model cache use symlinks; without it, models still work but files are copied (more disk) and a warning is printed | Off | Settings → System → For developers → Developer Mode |
| SSH key for GitHub | Not needed; HTTPS via `gh` works | None | — |

## 4. Known gotchas

| Gotcha | Impact | Rule |
|---|---|---|
| `python` on the PATH is Python 3.14 (via the Windows app alias), not 3.12 | Running bare `python` uses the wrong interpreter and the wrong packages | In `backend/`, always use `uv run python ...` / `uv run pytest` |
| The project path has **two spaces** (`Claude code  Sessions`) | Unquoted paths in scripts break | Always quote paths. Moving the folder would also move Claude's memory folder for this project, so it is left as is. |
| Git prints "LF will be replaced by CRLF" warnings | Harmless (Windows line-ending conversion, `core.autocrlf=true`) | Ignore |
| Laptop CPU (i5-1245U, low-power) | Too weak for heavy live models | Heavy models run on Groq / Nebius / Kaggle (Amendment 1); the laptop runs only light work |
| Large downloads ahead | Docling + PyTorch and its models now download on Kaggle, not the laptop; Kokoro (≈ 0.35 GB, already in `~/.cache/pipecat/kokoro-onnx/`) was rejected for live answers in Step 004 | Sizes are approximate; each download is stated before the step that needs it |
| Kaggle CLI 2.2.5 from PyPI is missing its `six` dependency | `kaggle` crashes with `ModuleNotFoundError: No module named 'six'` | Run it as `uv tool run --from "kaggle>=1.8" --with six kaggle ...` (or add `six` next to it when it becomes a project dependency in Step 006) |
| The repository is **public** | Anything committed is visible to everyone | Secrets only in `backend/.env`; recordings and books only in git-ignored folders |
