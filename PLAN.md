# Ustaad: build plan (v1: personal use, online)

> Working name. An audiobook for any book (PDF, scanned PDF, EPUB, slides) that becomes a tutor on a live call the moment you speak. It explains in English with a light Roman Urdu touch, points at diagrams with red dots, answers doubts from the book and the web, and spends as little LLM credit as possible.

---

## 1. Decisions and reasons

| Area | Decision | Why |
|---|---|---|
| Who v1 is for | Only you | No login, no hosting bill, no scaling. Build the core loop first. |
| Where the brain runs | Your laptop runs the server, API, database and voice activity detection; **heavy models run elsewhere** (Amendment 1, 2026-12-17) | Live speech-to-text on Groq's free tier; LLM and vision on Nebius; batch jobs (Docling, narration audio, embeddings) as Kaggle GPU notebooks. The laptop CPU (i5-1245U) is too weak for heavy live models, and free notebooks (Kaggle/Colab) can't host a live server. |
| Voice framework | Pipecat (Python) | Open source, self-hosted, swap any STT/LLM/TTS, built-in interruption handling, built-in `NebiusLLMService`, local `WhisperSTTService` and `KokoroTTSService`. |
| Connection | `SmallWebRTCTransport` + Tailscale (free personal plan) | No per-minute fee. Tailscale lets the phone reach the PC from anywhere; WebRTC media can't pass through HTTP-only tunnels. |
| LLM | Nebius Token Factory (your credits) | Open models; text, embeddings and vision available. No voice models there. |
| Speech-to-text | **Groq** hosted `whisper-large-v3-turbo` (free tier, `GroqSTTService` in Pipecat); fallback Cloudflare Workers AI Whisper (free), then a small local model | Free and fast on cloud GPUs. Limit to watch: 100 requests/day. The transcript's script doesn't matter: the LLM reads Urdu, Devanagari or Roman equally. |
| TTS, English (Original mode) | Kokoro-82M, generated for the whole book on **Kaggle GPU** | Apache-2.0, very good English, built into Pipecat. Pre-generated once, so playback needs no compute. |
| TTS, Hinglish (live answers) | Chosen by an ear test in Phase 0 Step 004: Azure free tier (if usable without a card), Kokoro Hindi voices (small, local), Sarvam (comparison); heavy Hinglish models only for pre-generation on Kaggle | You chose a Hinglish voice. No free cloud Hindi TTS is confirmed yet. Rule: heavy model offline, light fast model live. |
| Book parsing | Docling (+ Calibre for EPUB to PDF, LibreOffice for PPTX to PDF) | Open source; layout, reading order, tables, OCR, and the page position of every paragraph (needed for highlighting). Converting everything to PDF means the app needs only one viewer. |
| Diagrams and tables | Qwen2.5-VL-72B on Nebius, once per figure | Reads flowcharts and tables and can return box coordinates for the red dots. |
| Web research | Olostep (your credits) + book RAG | Search, scrape and sourced answers through one API you already have credits for. |
| Database | SQLite (relational tables + JSON columns) + sqlite-vec, one file per book | See section 3. |
| Python data layer | SQLModel (Pydantic + SQLAlchemy) | One model class validates LLM JSON output, stores it, and serves it through the API. |
| Backend API | FastAPI | Async, pairs naturally with Pipecat and SQLModel. |
| Background jobs | asyncio tasks + a `job` table | Single user. No Redis/Celery servers to run. |
| Web frontend | Vite + React 19 + TypeScript (TSX) + Tailwind 4 + shadcn/ui + Pipecat UI + react-pdf | Pipecat's official web client and ready-made Pipecat UI components (transcript, visualizers). Markup, style and logic live in one `.tsx` file. Vite instead of Next.js because the Python backend does the real work; no server rendering needed. |
| Android (later) | Kotlin + Jetpack Compose + Pipecat official Android SDK | Official SDK, Flutter-like syntax, you're confident in Kotlin, native background audio and earphone buttons. |

### Model roles (final names picked by measurement in Phase 0, not by name)

| Job | Candidates on Nebius (catalog page, 2026-12-17) | Measured on |
|---|---|---|
| Live answers (fast) | Qwen3-30B-A3B-Instruct-2507, gpt-oss-120b, Qwen3.8-27B, GLM-5.3-Flash, DeepSeek-V4.1-Flash (and `-fast` flavours) | Time to first token, quality on 20 sample doubts, Hinglish style |
| Deep reasoning | DeepSeek-V4-Pro, Kimi-K3, GLM-5.4 | Quality on 5 hard "why/how" questions |
| Book prep text (notes, glossary, likely doubts) | DeepSeek-V4-Pro, Kimi-K3, Qwen3.8-27B | Quality; speed doesn't matter |
| Vision (figures, tables, scanned pages) | DeepSeek-V4.1-Flash, Kimi-K3.1-Pro, Nemotron-3.5-Super-VL, GLM-5.2 | Correct table values, correct flow order, usable boxes |
| Embeddings | Local small multilingual model (multilingual-e5-small or EmbeddingGemma-300M) | Retrieval hits on 20 questions; small enough for the phone later |

The candidates above come from Nebius's public model page; exact ids are confirmed with `/v1/models` in Phase 0 Step 003 (the earlier list, with Llama-3.3-70B, DeepSeek R1/V3 and Qwen2.5-VL-72B, is no longer in the catalog). Names change; check again before each benchmark.

---

## 2. Architecture

```
                 ┌──────────────── Book prep (once per book, batch) ────────────────┐
 PDF/EPUB/PPTX ─►│ convert to PDF ─► Docling (paragraphs + positions, tables, figs)  │
                 │ figures/tables ─► Qwen-VL (description, steps + boxes)            │
                 │ chapters ─► big LLM (notes, glossary, likely doubts)              │
                 │ paragraphs ─► embeddings ; Kokoro ─► Original-mode audio          │
                 └───────────────► books/<id>/book.db + audio/ + original.pdf ◄──────┘

 Browser (React)                         PC backend (Python)
 ┌──────────────────────┐  WebRTC audio  ┌───────────────────────────────────────────┐
 │ PDF + highlight/dots │◄──────────────►│ Pipecat: VAD ─► Whisper ─► Tutor ─► TTS   │
 │ call panel, research │  RTVI events   │   Tutor = answer ladder + tools + LLM     │
 │ card, player         │◄───────────────│   Narrator = plays cached paragraph audio │
 └──────────────────────┘  REST (FastAPI)│ Research jobs (book RAG + Olostep)        │
                                         │ SQLite per book + app.db                  │
                                         └───────────────────────────────────────────┘
```

Two ways to listen:

- **Listen only:** plain audio player, no mic, no bot running. Zero compute.
- **Tutor on:** the Pipecat bot plays the narration *and* listens. One audio channel means the browser's echo cancellation works and interruption is native. When you speak, narration stops, the tutor answers, then narration resumes at the same sentence.

---

## 3. Database: why SQLite and not NoSQL

Our data is a mix:

- **Clearly relational:** book → chapter → section → paragraph; a cached answer belongs to a section; progress points to a paragraph.
- **Document-shaped:** figure analysis (steps with boxes), glossary entries, research reports, LLM outputs.

SQLite handles both: normal tables for the relations, JSON columns for the document parts (queryable with SQLite's JSON functions). It's "NoSQL inside SQL".

| Option | Verdict |
|---|---|
| **SQLite + JSON + sqlite-vec** | **Chosen.** No server, one file per book (easy backup, delete, copy to phone later), Android has SQLite built in, vector search in the same file. The single-writer limit doesn't matter for one user. |
| MongoDB | Needs a server process; its vector search is mainly the cloud (Atlas) product; can't travel to the phone. Our relations would be rebuilt by hand. |
| PostgreSQL + JSONB + pgvector | Excellent, but a server process and overkill for one user. **This is the upgrade path** if Ustaad becomes a multi-user product. The same table design carries over. |
| LanceDB / Chroma | Vector stores only; we'd still need a second database for everything else. |

Scale check: a 300-page book is roughly 3–5k paragraphs plus a few hundred cached answers. Exact vector search over that takes milliseconds. sqlite-vec is pre-1.0, so if it misbehaves we store vectors as BLOBs and use numpy cosine search. The design doesn't change.

### Tables (first draft)

`books/<id>/book.db`

| Table | Key columns | JSON columns |
|---|---|---|
| `book` | id, title, author, pages, prep_status, prep_cost_tokens | `toc` |
| `section` | id, chapter_no, title, page_start, page_end, order | `notes` (summary, key points) |
| `paragraph` | id, section_id, page, order, kind (text/heading/list/code/equation), text, audio_path, duration_ms | `bbox`, `word_timings` (later) |
| `figure` | id, section_id, page, kind (diagram/table/chart/image), caption, spoken_walkthrough | `bbox`, `steps` [{text, bbox}], `table_rows` |
| `glossary` | term, section_id, definition_en, explanation_hinglish, audio_path | |
| `likely_doubt` | id, section_id, question, answer_text, audio_path | |
| `embedding` | owner_type (paragraph/figure/doubt/qa), owner_id, vector | |
| `qa_cache` | id, section_id, question, answer_text, audio_path, variant_no, created_at, times_played, last_played_at | `sources` |
| `research_report` | id, topic, summary_text, created_at, tokens_used | `sections`, `sources` |
| `web_page_cache` | url, fetched_at, markdown_trimmed | |

`app.db` (you, across books)

| Table | Key columns | JSON columns |
|---|---|---|
| `progress` | book_id, paragraph_id, offset_ms, updated_at | |
| `bookmark` | book_id, paragraph_id/figure_id, kind (bookmark/look_later), note | |
| `session_log` | id, book_id, started_at, tokens_in, tokens_out, olostep_calls | `summary` |
| `preference` | key, value | e.g. `{"urdu_mix": 0.3, "examples": "fewer"}` |
| `job` | id, type, book_id, status, progress, error | `payload` |
| `heard` | book_id, paragraph_id, at, how (narrated/read_along/skipped) | |

Audio files live on disk (Opus); the DB stores paths. `paragraph.text` also gets a SQLite FTS5 full-text index (built in, free) for quote search.

---

## 4. Key behaviours

### 4.1 Answer ladder (cheapest first)

1. **Playback:** pre-generated paragraph audio. No LLM, no TTS.
2. **Glossary hit:** "CAC kya hai?" uses the prepared entry.
3. **Q&A cache:** only under the context rules in 4.2.
4. **Likely doubts:** prepared during book prep, with audio.
5. **RAG + fast model:** current section first, then a whole-book search (the LLM calls `search_book(query_in_english)`, so retrieval is English-to-English), plus figure notes. The answer is saved to `qa_cache`.
6. **Deep model:** only when the fast model reports low confidence or you say "detail mein samjhao".
7. **Not in the book:** the tutor says so first, then answers from general knowledge, labelled.

### 4.2 Context-aware cache (no repeated answer for a follow-up)

- **The cache is only checked when a question starts a new thread:** no exchange about this section in the last ~2 minutes, or right after narration resumed.
- **Inside a thread, never replay.** "Aur iska example?" or "to phir ye kyun?" always goes to the LLM with the conversation so far.
- **Match must be strict:** same book, same section, very high similarity (threshold tuned on real questions in Phase 3).
- **Re-ask rule:** if the matched answer was already played to you, it is **not** replayed. Asking again usually means it didn't land. The LLM gets the old answer plus "explain from a new angle, simpler, with a new example". The result is saved as a new variant.
- **Bypass:** "nahi, dobara socho" or "naya jawab do" skips the cache.
- **Invalidation:** if a book is re-prepared, its cached answers are dropped.

### 4.3 Deep research without silence (book + web)

Timeline when you say "is pe deep research karo":

| Time | What happens |
|---|---|
| 0–2 s | Tutor: "Theek hai, main deep research start kar raha hoon, ek-do minute lagenge. Tab tak basic overview sun lo…" and gives a 20–30 s overview from the book (fast model, streamed). |
| Background | An async tool call (`cancel_on_interruption=False`, so your talking doesn't kill it) runs the job: |
| | 1. **Plan** (fast model, one call): 3–5 sub-questions and English search queries. |
| | 2. **Gather in parallel:** whole-book RAG (local, milliseconds) + Olostep search for every query at the same time, then scrape the top ~5 URLs together (trimmed markdown, character cap). Olostep's sourced answers for quick factual sub-questions. |
| | 3. **Map in parallel** (fast model): each source shrinks to only the relevant facts + citation. This keeps the big model's input small. |
| | 4. **Reduce** (reasoning model): report = 30-second spoken summary + sections + examples + sources. |
| | 5. **Save** the report and the fetched pages (by URL) so the same topic never costs twice. |
| While waiting | The research card in the UI ticks through the steps. The voice gives short milestone updates only at natural pauses, never mid-sentence. You can keep listening or asking other things. |
| Done | At the next paragraph end: "Research ready hai, abhi sunoge?" Summary first, then sections on demand. |
| Limits | Hard timeout (~120 s) delivers what's ready; caps on sources and tokens; usage logged per session. |

### 4.4 Interruptions without wasting tokens

- **Everything streams.** The LLM streams to TTS sentence by sentence. When you interrupt, Pipecat cancels the LLM stream, so generation stops and you only use the tokens produced up to that point.
- **Short first, detail on demand.** Spoken answers are capped (~80–120 words, `max_tokens` cap) and end with an offer ("example chahiye?"). You pull more instead of the model pushing a long answer.
- **Long content is generated once and stored as text** (research reports, chapter explanations), then narrated chunk by chunk. Interrupting it wastes nothing: the text is saved and TTS is local and free. It resumes from the chunk.
- **Context only keeps what was actually spoken.** Pipecat records the spoken part of an interrupted answer, so the model knows exactly where it was cut.
- **Input tokens are the bigger cost** (context is resent every turn). Keep it small: system prompt + current section + top ~4 retrieved chunks + a rolling conversation summary (refreshed every ~6 turns by the fast model) + the last few turns.
- **Corrections become preferences.** "Itne examples mat do" is saved in `preference` and applies to future sessions.

### 4.5 Highlight and red dots

- v1: paragraph-level highlight from Docling boxes; figure steps from Qwen-VL boxes.
- The backend sends RTVI server messages to the browser: `{type: "highlight", page, bbox}` and `{type: "figure_step", figure_id, step}`, timed with the narration.
- Later: word-level highlight using word timings produced during book prep.

### 4.6 Voice control and navigation (stop, jump anywhere, read-along)

At runtime the tutor holds a map of the whole book: the table of contents, every paragraph and figure with its position, where narration is, which paragraphs are on your screen, and which ones you've already heard. Every paragraph's audio is pre-generated, so a jump starts instantly. A paragraph without audio yet is generated on the fly with Kokoro.

**Stop is instant and stays stopped.** The moment you start speaking, voice activity detection cuts the audio, before speech-to-text has even finished. Then your words decide what happens:

| You say | What happens |
|---|---|
| "stop", "bas", "bolna band karo" | Full stop. Silent, no auto-resume, no answer. The mic keeps listening for commands. |
| "ruko" + a question | Pause, answer, then resume at the same sentence. |
| "chalo", "continue" | Continue from where it stopped. |
| "next", "agla paragraph" | Start from the next paragraph. |
| "pichla", "dobara" | Go to the previous paragraph, or repeat the current one. |
| "is paragraph se start karo", "yahan se" | Start from the paragraph you're pointing at (see below). |
| "next" after reading a paragraph yourself | Start from the paragraph after the one you read. |
| "page 47 se", "chapter 3 se", "figure 4.2 samjhao" | Jump by structure. |
| "jahan likha hai '…'" | Quote search (see below). |
| "wo jahan pricing ki baat thi" | Fuzzy request: the LLM searches the book and asks you to pick if there's more than one match. |

Clear commands (most rows above) are matched by simple rules without any LLM, so they're instant and free. Only fuzzy requests reach the LLM, which calls the `goto(...)` and `search_book(...)` tools.

**How it knows which paragraph you mean by "this paragraph":**

1. **Tap:** tap or click a paragraph and choose "Yahan se padho". This is the most exact.
2. **Your screen:** the app reports which paragraphs are visible. The paragraph in the middle of the screen gets a light "focus" outline, so you always see what "yahan" refers to. If you scrolled while it was stopped, "yahan se" means that paragraph.
3. **Quote:** say a few words from the paragraph. A SQLite full-text search (FTS5) looks near the current page first, then the whole book, and jumps there. If there are two matches, it asks "page 45 wala ya page 112 wala?"
4. **Read-along (optional):** while it's stopped, if you read lines aloud, the speech-to-text is matched against nearby text, so the tutor follows where you are. "Next" then continues after what you read.

On the phone in pocket mode there's no screen, so options 3 and 4 plus page and chapter jumps do the work.

**It remembers what you've heard.** Heard, skipped and read-along paragraphs are logged. The tutor can say "aap ne page 40–42 skip kiye the, wo sunoge?", and the recap knows what you actually covered.

---

## 5. Step-by-step phases

One phase at a time. Each phase ends with something that works on its own. Don't start the next phase until the current one's "done when" is true. Sizes are rough, assuming a few hours a day.

### Phase 0: setup and spikes (~3–5 days)

Goal: prove the risky parts before building anything big.

Steps as revised by Amendment 1 (2026-12-17; details in `docs/development/000-project-discovery.md`):

- **001 Repo and toolchain:** Python 3.12 with uv, Node 26, pinned Pipecat. *(Done.)*
- **002 Cloud STT spike:** ~34 public clips (FLEURS English/Urdu/Hindi, Hinglish code-switched, real and mixed street noise) through Groq Whisper; latency from this laptop, error rates, script of the output.
- **003 Model benchmark:** 20 sample doubts through each Nebius fast-model candidate; time to first token, quality, token cost.
- **004 Live TTS ear test:** the same 10 Hinglish answer sentences through each live-TTS candidate; speed measured, you choose by ear.
- **005 Voice loop:** browser → SmallWebRTC → local VAD → Groq STT → Nebius fast model → chosen TTS → browser. Measure end of sentence → first audio, and stop time.
- **006 Parsing (Kaggle GPU):** Docling on public sample files (text PDF, scanned PDF, EPUB, PPTX). Check reading order and paragraph boxes.
- **007 Vision:** current Nebius vision candidates on ~5 diagrams/tables. Check flow order, table values and whether boxes line up.
- **008 Phase 0 review.**

Done when: you talk to a plain bot from the browser, the voice and models are chosen with numbers written in `docs/DECISIONS.md`, and Docling/vision output looks usable.

### Phase 1: book prep pipeline (~1 week, no UI)

- `python -m prep add <file>` converts, parses, analyses figures, writes notes/glossary/likely doubts, embeds, generates Original-mode audio, and writes the book pack.
- Every step is resumable (skips finished work) and logs token usage per book.
- A small script to query a book pack (search, show a figure's steps).

Done when: one real book of yours becomes a complete pack and you can query it from a script.

### Phase 2: listen mode web app (~1 week)

- Library page: upload, prep progress.
- Reader page: PDF (react-pdf) + highlight overlay + red dots on figures + player bar (play, pause, speed, next/prev, bookmark, look later).
- Tap any paragraph → "Yahan se padho".
- Focus outline on the paragraph in the middle of the screen; the app tracks which paragraphs are visible.
- Resume where you stopped; log heard and skipped paragraphs.

Done when: you listen to a whole chapter with the highlight following along, tap any paragraph and it starts there, close the tab, reopen, and it resumes. At this point you already have an audiobook for any PDF.

### Phase 3: live tutor call (~1–2 weeks)

- "Tutor on": the Pipecat bot narrates and listens; Pipecat UI for call state and transcript.
- Tools: next / previous / goto, explain paragraph, explain figure, search book, bookmark, look later, speed.
- Answer ladder levels 1–7 with the context-aware cache rules and the interruption/token rules.
- Voice control and navigation (section 4.6): instant stop that stays stopped, continue, next/previous, jump by page/chapter/figure, "yahan se", quote search, read-along. Clear commands go through rules, not the LLM.

Done when:
- mid-chapter you say "ruko, ye samajh nahi aaya", the first word of the answer comes within ~2–3 s, a follow-up gets a fresh answer, and narration resumes at the same sentence;
- "stop" silences it within a fraction of a second and it stays quiet until you say otherwise;
- "is paragraph se start karo" or a spoken quote starts exactly at the right paragraph.

### Phase 4: deep research (~1 week)

- Async research tool, overview-first, research card, milestone updates, delivery at a pause, saved reports.
- Olostep for the web; parallel gather and map; reasoning model for the report.

Done when: "is pe deep research karo" gives an overview immediately, a sourced report within ~1–2 minutes, and asking about the same topic tomorrow costs nothing.

### Phase 5: polish and showcase (~1 week)

Nothing here is core. Each item makes the app nicer to use or better to show.

- **Word-level highlight:** like karaoke, the exact word being spoken lights up, instead of the whole paragraph. Needs each word's timing in the audio, worked out once during book prep.
- **Smoother figure dots:** the red dot moves along the arrow from one step to the next instead of jumping.
- **"Explained" narration mode (optional):** the whole book narrated in the Hinglish explain style, pre-generated on Kaggle with the best Hinglish voice. Original English stays the default.
- **End-of-session recap:** when you stop for the day, a one-minute summary of what you covered and where you'll continue.
- **"Quiz me":** after a chapter, 3–5 spoken questions; you answer by voice and it tells you what you got right and what you missed. The questions are generated during book prep, so they're cheap.
- **Demo video:** a 1–2 minute screen recording of the app working (red dots, interrupting, jumping, deep research) for your portfolio. This is something you make for showing, not a feature.

### Phase 6: Android app (Kotlin + Compose)

- Reader + player + tutor call using the Pipecat Android SDK, connecting to your PC over Tailscale.
- Pocket mode: foreground service, lock-screen controls, earphone button = ask.

### Later (not v1)

- Offline level 1 (listen) and level 2 (answers from memory) using the book pack on the phone.
- Multi-user product: accounts, PostgreSQL + JSONB + pgvector, hosting, costs. Decide after the product/market brainstorm.

---

## 6. Repo structure

```
ustaad/
  backend/
    src/ustaad/   one Python package; subpackages are added when their phase starts (Step 001 decision)
      app/        FastAPI: books, upload, audio streaming, progress, WebRTC offer endpoint
      prep/       book prep pipeline (CLI + jobs)
      tutor/      Pipecat bot: pipeline, narrator, tools, answer ladder, cache rules
      research/   deep research jobs (book RAG + Olostep)
      store/      SQLModel models, vector search, migrations
    tests/        pytest
    spikes/       Phase 0 measurement scripts
    pyproject.toml, uv.lock
  web/            Vite + React + TSX + Tailwind + shadcn + Pipecat UI + react-pdf
  android/        (Phase 6)
  data/books/<book_id>/   book.db, original.pdf, audio/, figures/
  docs/           PLAN.md, DECISIONS.md
```

---

## 7. Risks and how we check them

| Risk | Check | Fallback |
|---|---|---|
| Hinglish TTS too slow or poor | Step 004 | Pre-generate more on Kaggle; Kokoro Hindi voice for live answers |
| Groq free STT limit (100 requests/day) or free tier changes | Step 002 counts requests | Cloudflare Workers AI Whisper (free), then a small local model |
| Network latency from Pakistan to cloud STT | Steps 002, 005 | Different provider or region |
| Qwen-VL boxes don't line up | Spike D | Docling figure boxes + numbered steps without per-step dots |
| sqlite-vec issues (pre-1.0) | Phase 1 | numpy cosine over BLOB vectors |
| Nebius model list changes | Phase 0 | Model names live in one config file |
| Pipecat API changes | Pin the version | Upgrade deliberately |
| PC must be on while you're out | — | Accept for v1; cloud hosting only if it becomes a product |
