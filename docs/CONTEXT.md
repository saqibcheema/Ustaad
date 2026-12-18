# Ustaad: full context from the planning conversation (Dec 16–17, 2026)

Everything the user asked for, every answer they gave, and every option we rejected, so no future session has to ask again. The build plan itself is in [../PLAN.md](../PLAN.md).

---

## 1. How the idea evolved

1. **First version (exam time):** a voice agent for PDFs and slides. You talk to it; it reads the PDF and explains in Roman Urdu. **Not** an overall summary: it should read exactly, translate exactly, or summarize one specific paragraph with an example when asked. It speaks in real time and also shows the text in chat. You can ask it when you're stuck.
2. **Final version (books, not exams):** the user has many books to read (self-learning, marketing, technical) but can't sit and read line by line. They want to **listen while eating or riding a bike**, like an audiobook, but with an AI tutor that understands where they're stuck and explains it. Basically **a live call with an AI tutor** about the book.
3. **Showcase goal:** also a portfolio project. The showcase screen: the PDF open with **red dots drawn on it**, and the AI tutor on the right side, speaking.

---

## 2. Every requirement the user stated

### Listening and reading
- Default narration: **Original English** (the book's exact words). Other modes available: *Explained* (faithful, paragraph by paragraph, Hinglish style) and *Quick* (key points).
- Never skip or summarize unless asked.
- The document stays on screen while the AI speaks in the background, with a small "AI is speaking" indicator (mobile idea).
- The document is **highlighted where it's reading**, so you see where it is and what's being explained.
- **Diagrams, workflow diagrams, tables and images must be read accurately.** Technical books have workflow diagrams.

### Language style
- **Not full Roman Urdu.** Mostly English with technical terms always in English, plus a light Roman Urdu touch so a Pakistani student gets the point easily.
- Example of the target style:
  > Book: "CAC must be lower than LTV for a business to be sustainable."
  > Tutor: "Simple si baat hai: agar ek customer laane ka CAC zyada hai aur wo customer apni poori lifetime mein LTV kam de raha hai, to business sustainable nahi. Socho aap ek clothing brand ho, Instagram ads se ek customer 2000 rupay mein aata hai aur saari life mein sirf 1500 ka saman khareedta hai. Seedha loss."
- Voice: the user chose a **Hinglish voice** (English terms clear, accent sounds somewhat Indian; accepted).

### Live call and control
- Feels like a real call with a tutor; you can interrupt any time.
- **"Stop / bolna band karo" stops it instantly and it stays stopped.**
- The user may then read a paragraph themselves and say **"next"** or **"is paragraph se start karo"**, and it starts from that paragraph.
- The agent knows the whole document at runtime and can jump anywhere.

### Doubts, memory and cost
- Everything prepared once must be **stored and reused**. Don't call the AI again and again; use RAG over stored data. Call the LLM only when the answer isn't already in memory.
- **But a related follow-up question must not get the same cached answer.** If the conversation context has moved on, answer fresh.

### Deep research
- When asked for deep research, the tutor **must not go silent**. It says it's researching in the background, gives a basic overview meanwhile, keeps the user informed, and narrates the detailed result when ready.
- Research covers **both the book and the web**. The user has **Olostep credits** for web search/scrape.
- Must be efficient: no big latency increase, no long waits.

### Tokens
- Interrupting a long answer ("ye nahi, aise karo") must not waste tokens. Manage generation efficiently.

### Platforms and UI
- Uses the app on the **phone (on the move) and laptop (desk) equally**.
- Web frontend: simple, clean UI. Syntax should be readable like Flutter, with **everything in one place, not separate HTML and CSS files**.
- Android app comes later.

### Formats
- All four: **text PDFs, scanned PDFs, EPUB, slides (PPTX)**.

### Constraints
- **Pipecat**, not Gemini Live API (too expensive).
- Open-source models on **Nebius Token Factory credits**: a good model for complex tasks, a cheap model for simple ones (like converting English into the Hinglish style).
- **No money for speech-to-text or text-to-speech** → open source only (or free tiers).
- **v1 is only for the user.**
- **Online first.** The user asked whether local RAG + real-time talk could work fully offline; answer below. Offline comes after online works.
- The user thought the data might be NoSQL and asked for the best database to be chosen by analysis (→ SQLite hybrid, see PLAN.md section 3).
- **(2026-12-17) Don't run the heavy models on the laptop CPU.** The user expects CPU inference to cause problems, both now and when using the app live from the phone. Use free GPUs and free hosted services instead (Kaggle, Colab, free spaces from companies, free API tiers). The plan amendment in [development/000 §Amendment 1](development/000-project-discovery.md) works out which workloads go where.
- **(2026-12-17) Save tokens across sessions.** The user wants new sessions to start cheaply: the project `CLAUDE.md` now says to read `DEVELOPMENT_PROGRESS.md` and only sections 9–10 of the latest report at session start, opening more only when needed.
- **(2026-12-17) Azure is dropped.** The user chose not to finish Azure for Students verification. Live Hinglish TTS candidates for Step 004 are Kokoro (light, CPU) and Sarvam (one-time credit, comparison).
- **(2026-12-17) Free accounts are set up** (by the user, with Claude opening pages and filling non-secret forms): Groq, Cloudflare Workers AI, Kaggle (phone-verified). Keys live only in the git-ignored `backend/.env`.
- **(2026-12-17) No personal recordings for now.** The user has no time to record; Step 002 should test speech-to-text on public recordings from the internet with known transcripts instead.

---

## 3. The user's answers to my questions

| Question | Answer |
|---|---|
| Hardware for open-source voice models | PC with 32 GB DDR4 RAM and an NVIDIA 2 GB GPU; will also use free Kaggle/Colab GPUs |
| Stack known best | Confident in Kotlin; knows Flutter/Dart; first preferred Flutter for web + Android |
| Voice for v1 | Hinglish voice |
| Where they'll listen | Both phone and laptop equally |
| Formats | Text PDF, scanned PDF, EPUB, PPTX |
| Default narration | Original English |
| v1 users | Only me |
| Offline | Online first, offline later |
| Web UI syntax | React + TSX (after seeing React and Reflex side by side) |
| Android | Kotlin + Jetpack Compose |
| Deep research source | Book + web, with Olostep credits for the web, efficient and low latency |

---

## 4. Answers I gave that the user accepted

- **Web vs Android:** the tutor's brain lives on the backend, so it works the same on both. Android wins for screen-off listening (bike), earphone buttons and offline later. Web wins for the showcase (big PDF with red dots), development speed and laptop use. Build backend first, then web, then Android.
- **Offline levels:** (1) offline listening with pre-generated audio: easy. (2) offline answers from memory (cache, glossary, likely doubts) with on-device speech-to-text and a small embedding model: doable. (3) brand-new answers offline need a 1–4B on-device LLM: possible but weaker, slower, heavier on battery; an experiment for later. The storage design (SQLite + sqlite-vec + small embedding model + audio files = "book pack") keeps levels 1 and 2 possible without rework.
- **Follow-up cache rule, deep research timeline, token rules, voice commands:** written in PLAN.md sections 4.2–4.6.

---

## 5. Options considered and rejected

| Option | Why not |
|---|---|
| Gemini Live API / OpenAI Realtime | Cost; the user chose Pipecat |
| Browser extension | Extensions can't control Chrome's built-in PDF viewer, don't run in Chrome on Android, and a backend is needed anyway |
| Flutter web | The Pipecat Flutter package is community-made and doesn't cover Flutter web |
| Reflex (all-Python UI) | Pipecat's web client would have to be wrapped by hand; more risk in the live-call part |
| Flutter for Android | Community wrapper; Kotlin has Pipecat's official Android SDK and the user is confident in Kotlin |
| Wrapping the web app (Capacitor) for Android | Mic is unreliable with the screen off |
| MongoDB | Needs a server, vector search is mainly the cloud (Atlas) product, can't travel to the phone |
| PostgreSQL now | Overkill for one user; it's the upgrade path for a multi-user product |
| Pure Urdu open voices (Matcha Urdu, Orpheus Urdu, XTTS Urdu fine-tune) | Need Urdu script and handle English terms weakly; the user chose Hinglish |
| Paid voice APIs (ElevenLabs, Soniox, Uplift AI, Deepgram) | No budget |
| ECC Claude Code plugin | 328 skills, 72 agents, 99 commands, 29 hooks; mostly for stacks not used here; blocking hooks; replaced by superpowers, frontend-design, security-guidance, context7 and Playwright |

---

## 6. Existing products checked (Dec 2026) and the gap

- **NotebookLM:** chat with citations; Audio Overviews in 80+ languages including Urdu, but they're podcast-style summaries; interactive mode English-only.
- **ChatGPT Voice (GPT-Live):** since Aug 2026 supports file uploads and Projects in voice; closest, but summarizes, has no reading cursor or highlight, loses its place in long PDFs.
- **Gemini Live:** "Talk Live about this" for PDFs on Android; same weaknesses.
- **Speechify / ElevenReader / Edge Read Aloud:** good read-aloud, no tutoring.
- **ElevenLabs Agents:** knowledge-base voice agent; retrieval picks chunks, bad for sequential reading; paid per minute.

**Gap:** nothing combines faithful paragraph-by-paragraph reading with a cursor, on-demand explanation in a Hinglish style, and voice + text + highlight together.

---

## 7. Showcase UI (agreed mockup)

- **Left:** the PDF page. The current paragraph is highlighted. A workflow diagram has numbered red dots on its steps; the step being explained is circled in red, upcoming steps are dashed.
- **Right:** the tutor call panel: avatar, "On call · 12:40", audio waveform, live transcript bubbles (tutor in Hinglish style, user's interruption on the right), buttons: Pause, Ask, speed (1.2x), Look later.
- The red dots are real, not decoration: Qwen-VL gives box coordinates during book prep, and the backend sends highlight events timed with the voice.

---

## 8. Open items

- ~~Pick the next step~~ **Decided 2026-12-17:** start building. The user supplied a development workflow and documentation standard (now in `docs/`), so building starts with a read-only audit and roadmap ([development/000](development/000-project-discovery.md)) and waits for approval. Product/market brainstorming is postponed.
- ~~Context7 authentication~~ **Done:** Context7 MCP is connected.
- **Model/effort rule (2026-12-17):** subagents use Haiku / Sonnet / Opus and low / medium / high effort by task complexity (table in CLAUDE.md).
- **Phase 0 measurements pending:** voice ear test, speech-to-text test with the user's voice and bike noise, Nebius model benchmark, Docling and Qwen-VL checks.

---

## 9. Bonus: the zero-code prompt from the exam-time discussion

For using ChatGPT Voice with a Project until Ustaad exists:

```
You are my study tutor. Always reply in Roman Urdu (Urdu in English letters), keeping technical terms in English.
Never summarize unless I say "summary" or "samjhao".
When I say "parho", go paragraph by paragraph: say the page and paragraph number, then translate that paragraph faithfully into Roman Urdu. Stop after each paragraph and wait for "aage".
When I say "samjhao": 1) meaning in 2-3 lines, 2) one real-life example from everyday life, 3) one likely exam question.
Answer doubts only from my document and give the page number. If it is not in the document, say so first.
```

## Update 2026-12-18 (Step 004, user's decisions)

- Live answer voice: Sarvam `bulbul:v4-flash`, fallback Sarvam `bulbul:v3`, chosen by the user's blind ear test (4.9 and 5.0 of 5).
- Kokoro and every other local voice are **not** to be used for live answers ("isko rehne do, isko iske andar use nahi karna"). If Sarvam fails, the tutor shows text.
- Sarvam's free credit (₹100) is an allowed paid resource; any recharge needs the user's OK.
- Sarvam's website is blocked in Pakistan; the user signs in through an India VPN. The API works without a VPN.
- Final (2026-12-18, later): Sarvam v4-flash live, v3 fallback, and **KittenTTS 2 Mini voice Arjun (speed 1.25–1.5) kept as the free backup voice** (the user accepts this small local model; Kokoro stays rejected). Chatterbox and Indic-Mio rejected (too slow; Indic-Mio sounds bad).
- Never automate throwaway sign-ups (temp mails, VPN) to farm free credits: refused as against provider terms.
- User's goal now: move on and build the complete web app, using free credits/GPUs (Groq, Nebius, Kaggle, Modal's free credit if needed).
