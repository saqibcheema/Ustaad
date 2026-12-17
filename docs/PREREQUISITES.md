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

| Needed for | Item | Required? | State | What to do |
|---|---|---|---|---|
| **Step 002** (STT spike) | ~10 recorded sentences in your voice (quiet room + outdoor/bike noise) **and the exact text of each** | **Required** | Not provided | Record with Windows Sound Recorder (built in) or your phone; any format ffmpeg reads (m4a, mp3, wav). Put them in `backend/spikes/inputs/` (git-ignored, stays private). |
| Step 002 | Approval to add `pipecat-ai[whisper]` and download Whisper models | **Required** | Pending | Download ≈ 1.6 GB for large-v3-turbo (approx.), less for smaller models. Nothing to install by hand. |
| **Step 003** (Nebius benchmark) | `NEBIUS_API_KEY` in `backend/.env` | **Required — blocker** | Not set | Copy `backend/.env.example` to `backend/.env` and paste your key after `NEBIUS_API_KEY=`. Never paste the key in chat. `.env` is git-ignored. |
| **Step 004** (voice loop) | A browser with mic access (Edge or Chrome) and a microphone | **Required** | Edge is built in | **Headphones strongly recommended**, so the bot's voice doesn't loop back into the mic. |
| **Step 005** (Hinglish voice) | Nothing to install (Kokoro comes through pip) | — | — | Free Kaggle account **only if** a Hinglish model needs a GPU; `HF_TOKEN` only if a model is gated. Decided in that step. |
| **Step 006** (book parsing) | 4 sample files: text PDF, scanned PDF, EPUB, PPTX | **Required** | Not provided | Use your own books. |
| Step 006 | LibreOffice (PPTX → PDF) and Calibre (EPUB → PDF) | **Only if** the convert-to-PDF path is kept (Docling reads EPUB/PPTX natively) | Not installed | Installed in Step 006 with your OK: `winget install TheDocumentFoundation.LibreOffice` and `winget install calibre.calibre`. |
| **Step 007** (vision) | Nebius key (as Step 003) + ~5 pages with diagrams/tables | **Required** | Not provided | — |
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
| Laptop CPU (i5-1245U, low-power) | Live speech-to-text may be slow | Measured in Step 002 before anything is built on it |
| Large downloads ahead | ≈ 156 Python packages incl. PyTorch (for Docling), plus models: Whisper large-v3-turbo ≈ 1.6 GB, Kokoro ≈ 0.3 GB, Docling models (size not yet measured) | Sizes are approximate; each download is stated before the step that needs it |
| The repository is **public** | Anything committed is visible to everyone | Secrets only in `backend/.env`; recordings and books only in git-ignored folders |
