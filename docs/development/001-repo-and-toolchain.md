# 001 — Repo and toolchain

| | |
|---|---|
| Step | 001 |
| Title | Repo and toolchain |
| Date | 2026-12-17 |
| Phase | Phase 0 (setup and spikes) in [PLAN.md](../../PLAN.md) |
| Status | **Complete** (the first commit was made and pushed after this report was written; see "Update" at the end) |
| Product code changed | None (there is no product code yet) |

This report follows [DOCUMENTATION_STANDARD.md](../DOCUMENTATION_STANDARD.md). The plan for this step was approved in [report 000, section 6](000-project-discovery.md).

---

## 1. Step overview

**Goal.** Give the project a working, reproducible, tested Python toolchain and a Git repository, so every later step (speech-to-text spike, Nebius benchmark, voice loop) starts from a clean base instead of mixing setup problems with real work.

**Scope.**

- Install two machine-level tools: **uv** (Python project manager) and **ffmpeg** (audio/video converter).
- Create a Git repository with a safe `.gitignore`.
- Create the Python project in `backend/`, pinned to Python 3.12, with the Pipecat voice framework at an exact version.
- Add lint/format (ruff) and test (pytest) tooling, plus a smoke test.
- Add `backend/.env.example` (names of secret settings, no values).
- Start `docs/DECISIONS.md` and create `PROJECT_DOCUMENTATION.md`; update `DEVELOPMENT_PROGRESS.md`.

**Prerequisites.** Report 000 approved by the user; the user approved installing uv and ffmpeg through winget.

**Acceptance criteria** (from report 000, section 6, row 001) and how they ended up:

| Criterion | Result |
|---|---|
| `uv run pytest` passes a smoke test | Met (3 passed) |
| `import pipecat` works | Met (inside the smoke test) |
| `ruff check` clean | Met |
| First commit made | **Not met yet.** Waiting for the user's Git name/email (section 10). |
| Folder skeleton from PLAN §6 | Met in a smaller form: see the layout decision in section 3 |

---

## 2. What was built

1. **Two tools installed with winget:** uv 0.13.16 and ffmpeg 9.1 (full build from gyan.dev).
2. **A Git repository** at the project root (`git init -b main`).
3. **[`.gitignore`](../../.gitignore)** that keeps secrets, virtual environments, caches, large model files and personal data out of Git.
4. **A Python project in [`backend/`](../../backend/)**:
   - [`pyproject.toml`](../../backend/pyproject.toml): project name, Python range, dependencies, ruff and pytest settings.
   - [`.python-version`](../../backend/.python-version): contains `3.12`.
   - [`uv.lock`](../../backend/uv.lock): the exact resolved version of every package (53 packages).
   - [`src/ustaad/__init__.py`](../../backend/src/ustaad/__init__.py): the empty-but-valid application package.
5. **[`backend/.env.example`](../../backend/.env.example):** the names `NEBIUS_API_KEY`, `OLOSTEP_API_KEY`, `GROQ_API_KEY`, `HF_TOKEN`, all with empty values.
6. **[`backend/tests/test_smoke.py`](../../backend/tests/test_smoke.py):** three tests.
7. **Documentation:** [`docs/DECISIONS.md`](../DECISIONS.md) (toolchain decisions), [`PROJECT_DOCUMENTATION.md`](../../PROJECT_DOCUMENTATION.md) (created now, because there is finally something to install and run), and an updated [`DEVELOPMENT_PROGRESS.md`](../../DEVELOPMENT_PROGRESS.md).

**What the product can do after this step:** nothing user-facing. See section 9.

**Deliberately not included:**

- Pipecat extras (`whisper`, `nebius`, `kokoro`, `webrtc`). Each is added in the step that needs it, to keep this step small and the install light.
- Empty placeholder folders or modules for `prep`, `tutor`, `research`, `store`, `app`. They are created when their phase starts.
- The web app (Node/Vite) and any API server.
- A `.env` file. The user creates it and types their own keys; Claude never handles key values.

---

## 3. Why it was built

**The problem.** Right now the machine has no Python project manager, no ffmpeg and no Git repo. Without them, Step 002 (the speech-to-text spike) would start with environment trouble, and any result would be hard to reproduce on another day or another machine.

**Why now.** Everything else in the roadmap depends on it (report 000, section 6: "001 is needed by everything").

### Decisions and the reasons for them

The same decisions are in the table in [`docs/DECISIONS.md`](../DECISIONS.md). Here they are with the alternatives.

**Python 3.12, although the machine default `python` is 3.14.8.**
Pipecat needs 3.11 or newer, so 3.12 is allowed. Many audio and machine-learning packages (for example `onnxruntime` and `ctranslate2`, which Whisper and Kokoro rely on) publish ready-made Windows builds ("wheels") for new Python versions late. Python 3.14 is very new, so choosing it risks a build failure that has nothing to do with our code. 3.12 is mature and well supported.

**uv as the package manager.** Alternatives considered:

| Option | Why not |
|---|---|
| `pip` + `venv` + `requirements.txt` | Slower; cannot install or select a Python version by itself; no lockfile by default (so installs can differ between days) |
| Poetry | Heavier and slower; more concepts to learn; uv covers the same needs |
| Conda | Large; its main benefit (non-Python binary packages) is not needed here |

**Exact pin `pipecat-ai==1.18.0`, not a range like `>=1.18`.** Pipecat changes its API between releases (report 000, section 4.1 notes deprecations and announced removals). An exact pin means an upgrade only happens when we choose it, and the smoke test fails if the version drifts. Every other package is pinned by the lockfile.

**Keep Node 26 instead of installing Node 22.** This resolves conflict C8 of report 000. PLAN.md said Node 22, but Vite 8.4.4 declares `engines.node: ^20.19.0 || >=22.12.0` (checked with `npm view vite engines`). Node 26 satisfies `>=22.12.0`, so a second Node install would add nothing. The Pipecat web packages were not checked; that happens in Phase 2 when the web app is created.

**One package `backend/src/ustaad/`, not separate top-level folders.** This is a **small deviation from [PLAN.md §6](../../PLAN.md)**, which listed separate top-level `app/`, `prep/`, `tutor/`, `research/`, `store/` folders. Reasons:

- A single top-level import name (`ustaad`) cannot clash with generic names. A top-level package called `app` or `store` easily collides with other libraries or scripts.
- The `src/` layout means tests import the **installed** package, not loose files that happen to be in the current directory. That catches packaging mistakes early.
- Those names still exist, as subpackages (`ustaad.prep`, `ustaad.tutor`, and so on), created when their phase starts. Creating empty ones now would be dead code.

PLAN.md §6 was updated to show this layout, and the decision is recorded in `DECISIONS.md`.

**`.gitignore` details worth knowing:**

- `.env` and `.env.*` are ignored, but `!.env.example` re-includes the template. Real keys never reach Git; the template does.
- `/data/` and `/models/` start with a slash, which anchors them to the repository root. A future Python package named `models` (for example `ustaad/models/`) is therefore never ignored by accident.
- `*.onnx`, `backend/spikes/inputs/` and `backend/spikes/outputs/` are ignored: model files are large and re-downloadable, and spike inputs/outputs contain the user's voice recordings and sample books, which are personal and large.

---

## 4. How it works

### 4.1 Installing the tools

Claude ran winget (with the user's approval):

- `astral-sh.uv` gave **uv 0.13.16**.
- `Gyan.FFmpeg` gave **ffmpeg 9.1 full build** from gyan.dev.
- winget also pulled the **Microsoft Visual C++ 2015+ x64 redistributable** as a dependency of uv. This was not separately verified.

The programs live under `%LOCALAPPDATA%\Microsoft\WinGet\Packages\` (`astral-sh.uv_...\uv.exe` and `Gyan.FFmpeg_...\ffmpeg-9.1-full_build\bin\ffmpeg.exe`). winget added their folders to the **user PATH** (the list of folders Windows searches when you type a command). This only affects **new** terminals; a terminal opened before the install must be closed and reopened. Claude's own shell started before the install, so it called both programs by full path.

### 4.2 Creating the Python project

```text
git init -b main                     (project root)
uv init --package --name ustaad --python 3.12 --no-readme --vcs none     (inside backend/)
uv add "pipecat-ai==1.18.0"
uv add --dev pytest ruff
```

- `uv init --package` creates a project that can be installed as a package, with the `src/ustaad/` layout. `--vcs none` stops uv from creating a second Git repo inside `backend/`.
- Claude then edited the generated `pyproject.toml`: wrote a real description; set `requires-python = ">=3.12,<3.13"`; removed the generated `ustaad = "ustaad:main"` script entry and the "Hello from ustaad" demo function (dead code); and added the ruff and pytest settings.
- `uv add` resolved dependencies and wrote `uv.lock`. `uv add --dev` put pytest (resolved 9.2.0) and ruff (resolved 0.17.7) into the `dev` dependency group.
- `uv.lock` records **53 resolved packages**.

### 4.3 How the pieces connect when you run a test

```text
uv run pytest
  -> reads backend/.python-version and pyproject.toml
  -> creates/uses backend/.venv (Python 3.12), installs exactly what uv.lock lists
  -> installs the `ustaad` package from backend/src/ into that venv
  -> runs pytest, which collects backend/tests/test_smoke.py
```

### 4.4 Secrets

[`backend/.env.example`](../../backend/.env.example) is a template. The user copies it to `.env` and fills in their own keys. `.env` is ignored by Git. Nothing reads `.env` yet; it is first needed in Step 003 (Nebius key).

---

## 5. Technical learning breakdown

### 5.1 uv, `pyproject.toml` and `uv.lock` (compared with Gradle)

Since you know Kotlin and Android, this mapping may help:

| Python world | Android/Kotlin world | What it is |
|---|---|---|
| **uv** | Gradle (the tool you run) plus the Gradle wrapper/JDK toolchain | Installs the right Python, creates the virtual environment, installs packages, runs commands |
| **`pyproject.toml`** | `build.gradle.kts` | Human-written project file: name, Python version, dependencies, tool settings |
| **`uv.lock`** | A dependency lockfile (for example Gradle's dependency locking) | Machine-written file: the exact version and hash of every package, including packages your packages need |
| **`.python-version`** | `jvmToolchain(17)` / `.sdkmanrc` | Which interpreter version this folder uses |
| **`.venv/`** | The build output plus a private classpath | A private folder of installed packages for this project only |
| **`src/ustaad/`** | `src/main/kotlin/...` | Where the application code lives |

**Virtual environment ("venv"):** a private folder holding one project's Python and packages, so projects on the same machine do not disturb each other.

**Lockfile:** `pyproject.toml` says "pipecat 1.18.0 and whatever it needs"; the lockfile says exactly which version of each of the 53 packages was chosen (for example `aiohttp 3.14.5`), with download hashes. Anyone running `uv sync` later gets the same set. You do not edit it by hand.

Commands used and what they mean:

| Command | Meaning |
|---|---|
| `uv sync` | Make `.venv` match the lockfile exactly |
| `uv run <cmd>` | Run a command inside the project's venv (syncs first if needed) |
| `uv add <pkg>` | Add a dependency to `pyproject.toml`, update the lock, install it |
| `uv add --dev <pkg>` | Same, but in the `dev` group (tools only needed while developing) |
| `uv lock --check` | Confirm the lockfile still matches `pyproject.toml`, without changing anything |

### 5.2 Walkthrough of `pyproject.toml`

File: [`backend/pyproject.toml`](../../backend/pyproject.toml).

- `[project]`: name `ustaad`, version `0.1.0`, description. `requires-python = ">=3.12,<3.13"` refuses any other Python, so an accident like running on 3.14 fails clearly instead of oddly.
- `dependencies = ["pipecat-ai==1.18.0"]`: the exact pin. This installs only Pipecat's base package; its optional features (called **extras**, written like `pipecat-ai[whisper]`) are added later.
- `[build-system]` with `uv_build`: tells tools how to build the package so `src/ustaad/` can be installed. uv generated this.
- `[tool.ruff]`: `line-length = 100`, `target-version = "py312"`.
- `[tool.ruff.lint] select = ["E","F","I","B","UP","SIM","ASYNC"]`:
  - **E, F**: style errors and real mistakes such as unused imports or undefined names.
  - **I**: sorted imports.
  - **B**: patterns that are likely bugs.
  - **UP**: suggests modern Python syntax.
  - **SIM**: suggests simpler code.
  - **ASYNC**: mistakes in `asyncio` code. This matters because the voice pipeline is asynchronous.
- `[tool.pytest.ini_options]`: `testpaths = ["tests"]` (look only in `tests/`) and `addopts = "-ra"` (print a short reason for every skipped or failed test at the end).
- `[dependency-groups] dev`: pytest and ruff.

**ruff** is one fast program that does both **linting** (finding likely mistakes and style problems, like Android Lint/detekt) and **formatting** (making code layout uniform, like ktlint/spotless).

### 5.3 The package file and importlib.metadata

[`backend/src/ustaad/__init__.py`](../../backend/src/ustaad/__init__.py) contains a docstring and:

```python
from importlib.metadata import version
__version__ = version("ustaad")
```

`importlib.metadata` is part of Python's standard library. It reads the version number of an **installed** package from its metadata. The version is therefore written once, in `pyproject.toml`, and the code reads it from there instead of duplicating it. The docstring also lists the planned subpackages (`prep`, `tutor`, `research`, `store`, `app`) as a note, not as code.

### 5.4 The smoke tests

File: [`backend/tests/test_smoke.py`](../../backend/tests/test_smoke.py).

A **smoke test** is a very small test that only checks the basics are alive (the name comes from powering on hardware and seeing whether smoke appears). It does not test product behaviour; there is none yet. It is still useful because it catches:

- the wrong Python interpreter being used,
- a broken or partial installation,
- a package version silently changing (drift).

The three tests:

| Test | What it checks | What failure would mean |
|---|---|---|
| `test_python_is_3_12` | `sys.version_info[:2] == (3, 12)` | The venv was created with another Python |
| `test_ustaad_package_imports` | `import ustaad` works and `ustaad.__version__` equals the installed metadata version | The package is not installed or not importable (for example a wrong `src/` layout) |
| `test_pipecat_is_pinned_version` | `import pipecat` succeeds and `version("pipecat-ai") == "1.18.0"` | Pipecat is missing, broken, or was upgraded without a decision |

The `# noqa: F401` comment on `import pipecat` tells ruff that the "unused import" is intentional: the import itself is the test.

### 5.5 ffmpeg and the environment variables

**ffmpeg** is a command-line tool that converts audio and video between formats. It is needed later to decode the user's recordings for Whisper (Step 002) and to encode narration as small Opus files. Installed now so Step 002 does not stall.

The four names in `.env.example`:

| Variable | Used for | Needed from |
|---|---|---|
| `NEBIUS_API_KEY` | Nebius Token Factory (LLM, vision) | Step 003 |
| `OLOSTEP_API_KEY` | Olostep web search/scrape | Phase 4 |
| `GROQ_API_KEY` | Optional free speech-to-text fallback | Only if used |
| `HF_TOKEN` | Hugging Face token for model downloads | Only if a download requires it |

---

## 6. Integration with previous work

- **Depends on:** report 000 (the approved plan) and the project instruction files. There is no earlier code.
- **Contracts created for later steps:** the `backend/` project and its lockfile; the `ustaad` import name; the `.env.example` variable names; the rule that dependencies are added with `uv add` so `uv.lock` stays in sync.
- **Changed in existing files:** [PLAN.md §6](../../PLAN.md) (repo structure) now shows the `backend/src/ustaad/` layout; no other product decision changed. `DEVELOPMENT_PROGRESS.md` was updated; `PROJECT_DOCUMENTATION.md` was created (report 000 had said it would be created in this step).
- **Deviation from PLAN.md §6:** single `ustaad` package instead of separate top-level folders (section 3). Node 22 is replaced by the installed Node 26 (resolves C8).
- **Migrations / backward compatibility:** not applicable; nothing existed before.
- **Risks and limitations:** Pipecat's base package only is installed, so Step 002 must add the `whisper` extra and may pull in more packages (and change `uv.lock`). Windows wheel availability for Whisper-related packages on Python 3.12 is expected but not yet verified.

---

## 7. Testing and verification

All commands were run inside `backend/` with `uv run` unless noted. The results below are the real output of those runs.

| Command | Result |
|---|---|
| `uv --version` | `uv 0.13.16 (8787597ab 2026-12-15 x86_64-pc-windows-msvc)` |
| `ffmpeg -version` | `ffmpeg version 9.1-full_build-www.gyan.dev` |
| `uv run python --version` | `Python 3.12.8` |
| `uv run pytest` | `collected 3 items`, `tests\test_smoke.py ...`, `3 passed in 0.07s` |
| `uv run ruff check .` | `All checks passed!` |
| `uv run ruff format --check .` | `2 files already formatted` |
| `uv lock --check` | `Resolved 53 packages` (lockfile is in sync with `pyproject.toml`) |
| `npm view vite engines` | `{ node: '^20.19.0 || >=22.12.0' }` |

**Bugs found:** none recorded in this step.

**Not tested or not verified (stated honestly):**

- The tests were not deliberately broken to prove they fail on drift (for example by changing the pin and re-running).
- `pip-audit` (dependency vulnerability scan) was not run yet. It is planned before each phase ends ([report 000, section 7](000-project-discovery.md)).
- The Visual C++ redistributable install was not checked.
- Claude did not check `uv` and `ffmpeg` from a brand-new terminal, because its own shell predates the install. Please check this yourself (below).
- The first Git commit has not been made (no Git user name/email configured for this repo yet).
- Nothing was run on any other machine.

### Manual tests for you

Open a **new** PowerShell window (so it sees the updated PATH):

```powershell
uv --version
ffmpeg -version
cd "C:\Users\User\Claude code  Sessions\Ustaad\backend"
uv sync
uv run pytest
uv run ruff check .
```

Expected: a uv version line (`uv 0.13.16`), an ffmpeg version line (`ffmpeg version 9.1-full_build-www.gyan.dev`), a clean sync, `3 passed`, and `All checks passed!`.

Optional now (required from Step 003): copy `backend\.env.example` to `backend\.env` and type your own keys in it. Then, from the project root, run `git status` and confirm `.env` is **not** listed (that proves the ignore rule works). Never paste key values into the chat.

---

## 8. Repository changes

| Path | Change | Why |
|---|---|---|
| `.git/` | Created (`git init -b main`) | Version history; required by the workflow |
| [`.gitignore`](../../.gitignore) | Created | Keep secrets, caches, models, personal data out of Git |
| [`backend/pyproject.toml`](../../backend/pyproject.toml) | Created by `uv init`, then edited | Project definition, ruff and pytest settings |
| [`backend/.python-version`](../../backend/.python-version) | Created by `uv init` | Pin Python 3.12 |
| [`backend/uv.lock`](../../backend/uv.lock) | Generated by `uv add` | Exact dependency versions (53 packages) |
| [`backend/src/ustaad/__init__.py`](../../backend/src/ustaad/__init__.py) | Created, then rewritten | Application package exposing `__version__` |
| [`backend/tests/test_smoke.py`](../../backend/tests/test_smoke.py) | Created | Toolchain smoke tests |
| [`backend/.env.example`](../../backend/.env.example) | Created | Names of secret settings |
| [`docs/DECISIONS.md`](../DECISIONS.md) | Created | Toolchain decisions table |
| [`PLAN.md`](../../PLAN.md) | Section 6 updated | Show the single-package `backend/src/ustaad/` layout |
| [`PROJECT_DOCUMENTATION.md`](../../PROJECT_DOCUMENTATION.md) | Created | Master guide (first version) |
| [`DEVELOPMENT_PROGRESS.md`](../../DEVELOPMENT_PROGRESS.md) | Updated | Status tracker |
| `docs/development/001-repo-and-toolchain.md` | Created | This report |

**Dependency changes:** runtime `pipecat-ai==1.18.0`; dev `pytest` (resolved 9.2.0) and `ruff` (resolved 0.17.7).
**Machine-level changes (outside the repo):** uv and ffmpeg installed with winget; user PATH extended by winget.
**Not changed:** `.venv/` is generated and git-ignored; `backend/.env` does not exist.

---

## 9. State of the product after this step

**Nothing user-facing exists.** There is no app, no voice, no book reading, no API, no web page. The product has exactly this:

| Item | State |
|---|---|
| Python 3.12 project with locked dependencies | Complete and tested |
| Pipecat 1.18.0 (base package) | Installed and import-tested; no pipeline built |
| Lint, format and test tooling | Complete |
| Smoke tests (3) | Passing |
| ffmpeg and uv on the machine | Installed; PATH in a fresh terminal awaiting your check |
| Git repository | Created; no commit yet |
| Everything in PLAN.md Phases 1 to 6 | Pending |

---

## 10. Next step

**Before Step 002 (small decision, needed from you):** tell me the Git **name and email** to use for commits in this repo (they only need to be what you want shown in history; a private no-reply address is fine). With that, the first commit can be made and this step fully closes. Also run the manual tests above and tell me the result.

**Proposed Step 002: speech-to-text spike.**

- **What:** measure faster-whisper (`large-v3-turbo` and smaller sizes, int8, on CPU) and `urdu-whisper-turbo` on your own recorded sentences. For each model, record per-sentence latency, real-time factor (processing time divided by audio length; below 1 means faster than real time) and word error rate (the share of words the model got wrong). Free, no paid credits.
- **Why next:** CPU speech-to-text on the i5-1245U laptop is the riskiest unknown in the plan ([report 000, section 4.2](000-project-discovery.md)). If it is too slow, the voice-loop design must change, so it is measured before anything is built on top of it.
- **Dependencies:** this step (uv project, ffmpeg).
- **Acceptance criteria:** latency, real-time factor and word error rate recorded per model in `docs/DECISIONS.md`; a model chosen, or a fallback (smaller model, Groq free tier, streaming) decided.
- **Needed from you:**
  1. About 10 recorded sentences (some in a quiet room, some with outdoor or bike-style noise), plus the exact text you read for each.
  2. Approval to add the `pipecat-ai[whisper]` extra (this changes `uv.lock`) and to download Whisper models (about 1.5 GB for `large-v3-turbo`).

I will not start Step 002 until you approve.

---

## Update (2026-12-17, after the report was written)

The open item "First commit made" is now **met**. This section records the change; the sections above are kept as written.

- Commit identity, set for this repository only (`git config` without `--global`): name `Saqib Cheema`, email `166100722+saqibcheema@users.noreply.github.com` (GitHub's private no-reply address, so the personal email never appears in the public history).
- First commit: `713615e` "Set up project docs, workflow and Python toolchain (Steps 000-001)", 17 files.
- Published to the public repository <https://github.com/saqibcheema/Ustaad> at the user's request: remote `origin` over **HTTPS** (this machine has no SSH key; the GitHub CLI `gh` is signed in), `main` pushed and set as the default branch (checked with `gh repo view`).
- Before pushing, all 17 files were scanned for keys, tokens, passwords, private keys and `.env` files: none found. Ignored and not published: `backend/.venv/`, `backend/.pytest_cache/`, `backend/.ruff_cache/`.

## Update 2 (2026-12-17): open verification items closed

Four items listed as "not tested or not verified" in section 7 were checked during the environment review that produced [docs/PREREQUISITES.md](../PREREQUISITES.md):

| Item | How it was checked | Result |
|---|---|---|
| Smoke test fails on version drift | A scratch copy of `test_smoke.py` with the pin changed to `0.0.0` was run with `uv run pytest` (the real test file was not edited) | `1 failed, 2 passed`: `test_pipecat_is_pinned_version` failed as it should |
| Dependency vulnerabilities | `uv export` to a requirements file, then `pip-audit -r` (run through `uv tool run`, not added to the project) | `No known vulnerabilities found` |
| Visual C++ runtime | Registry key `HKLM\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64` | Version 14.51 present |
| uv / ffmpeg in a new terminal | PATH rebuilt from the user + machine registry values, then `Get-Command` | Both found |

Still not verified: nothing was run on another machine.
