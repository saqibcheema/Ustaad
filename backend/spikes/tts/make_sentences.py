"""Build the 10 Hinglish tutor sentences used by the TTS ear test.

  Plan only (default; sends nothing):   uv run python -m spikes.tts.make_sentences
  Pipeline test (fake rewrite, free):   uv run python -m spikes.tts.make_sentences --dry-run
      -> writes sentences.dryrun.jsonl, never sentences.jsonl
  Real, PAID run (10 Nebius requests):  uv run python -m spikes.tts.make_sentences --confirm-paid

WHY two forms of each sentence: Hindi voices (Kokoro hf_alpha/hm_omega, Sarvam) read Devanagari
well but mangle Roman Urdu spelling, while English-first voices (Kokoro af_heart, ElevenLabs)
are tested on the Roman text. The Devanagari form is a Nebius rewrite (Hindi/Urdu words in
Devanagari, English technical terms left in Latin letters).

Money safety: the rewrite is the only paid call; it needs --confirm-paid, is cached in
spikes/outputs/tts/rewrites.jsonl, and a re-run with everything cached sends 0 requests.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

from spikes.llm.common import worst_case_cost
from spikes.llm.nebius_bench import BASE_URL, EXTRA_BODY, PRICES
from spikes.tts.common import first_sentences

BACKEND_DIR = Path(__file__).resolve().parents[2]
TTS_DIR = BACKEND_DIR / "spikes" / "tts"
SENTENCES_PATH = TTS_DIR / "sentences.jsonl"
DRYRUN_SENTENCES_PATH = TTS_DIR / "sentences.dryrun.jsonl"
LLM_RESULTS_PATH = BACKEND_DIR / "spikes" / "outputs" / "llm" / "results.jsonl"
REWRITE_CACHE_PATH = BACKEND_DIR / "spikes" / "outputs" / "tts" / "rewrites.jsonl"

MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
SOURCE_PHASE, SOURCE_REPEAT = "fast", 0
# Roman-Urdu-mix questions of the Step 003 set; the first 10 with a cached answer are used.
PREFERRED_QUESTIONS = [
    "d02",
    "d03",
    "d05",
    "d07",
    "d09",
    "d10",
    "d12",
    "d13",
    "d15",
    "d16",
    "d18",
    "d20",
]
COUNT = 10
MAX_TOKENS = 400  # Devanagari tokenizes badly; 300 characters can need ~300 tokens
MAX_RETRIES = 3
TIMEOUT_S = 60.0
CHARS_PER_PROMPT_TOKEN = 3  # pessimistic, like nebius_bench, so the worst case stays an upper bound

REWRITE_SYSTEM_PROMPT = (
    "You prepare text for a Hindi text-to-speech voice. Rewrite the user's Roman Urdu / English "
    "mix so that all Hindi and Urdu words are written in Devanagari script, while English "
    "technical terms (for example CAC, LTV, funnel, API) stay in Latin letters. Keep the same "
    "meaning and the same sentences. Reply with ONLY the rewritten text: no quotes, no "
    "explanation, no markdown."
)

# roman text -> devanagari text (injectable so tests and --dry-run never touch the network)
Rewriter = Callable[[str], str]


def pick_rows(
    results: list[dict[str, Any]], model: str = MODEL, count: int = COUNT
) -> list[dict[str, Any]]:
    """Choose `count` Step 003 answers (phase fast, repeat 0), preferring Roman-Urdu questions."""
    by_q = {
        r["question_id"]: r
        for r in results
        if r.get("phase") == SOURCE_PHASE
        and r.get("model") == model
        and r.get("repeat") == SOURCE_REPEAT
        and (r.get("text") or "").strip()
    }
    chosen = [q for q in PREFERRED_QUESTIONS if q in by_q][:count]
    return [
        {
            "id": f"s{i:02d}",
            "source_question_id": qid,
            "roman": first_sentences(by_q[qid]["text"], 2),
        }
        for i, qid in enumerate(chosen, 1)
    ]


def build_rewrite_messages(roman: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": REWRITE_SYSTEM_PROMPT},
        {"role": "user", "content": roman},
    ]


def clean_rewrite(text: str) -> str:
    """Strip code fences and wrapping quotes the model might add despite the instructions."""
    text = re.sub(r"^```\w*\s*|\s*```$", "", text.strip())
    text = text.strip().strip("\"'“”").strip()
    return re.sub(r"\s+", " ", text)


def fake_rewrite(roman: str) -> str:
    """--dry-run stand-in: a Hindi prefix plus the Roman text (valid Devanagari + Latin mix)."""
    return "यह एक परीक्षण वाक्य है। " + roman


def request_worst_case(roman: str) -> float:
    prompt_chars = sum(len(m["content"]) for m in build_rewrite_messages(roman))
    return worst_case_cost(prompt_chars // CHARS_PER_PROMPT_TOKEN, MAX_TOKENS, PRICES[MODEL])


def plan_text(rows: list[dict[str, Any]], cache: dict[str, str]) -> str:
    todo = [r for r in rows if r["roman"] not in cache]
    worst = sum(request_worst_case(r["roman"]) for r in todo)
    chars = sum(len(r["roman"]) for r in rows)
    return (
        f"PLAN (nothing is sent). {len(rows)} sentences, {chars} characters in total.\n"
        f"  {len(todo)} requests, worst case ${worst:.4f} "
        f"({len(rows) - len(todo)} already cached)\n"
        "Add --confirm-paid to run for real (uses Nebius credits)."
    )


def build_sentences(
    rows: list[dict[str, Any]], cache: dict[str, str], rewrite: Rewriter
) -> tuple[list[dict[str, Any]], dict[str, str], int]:
    """Fill `devanagari` for every row, calling `rewrite` only for texts not in the cache.

    Returns (final rows, updated cache, number of requests sent).
    """
    cache = dict(cache)
    sent = 0
    out = []
    for row in rows:
        if row["roman"] not in cache:
            cache[row["roman"]] = rewrite(row["roman"])
            sent += 1
        out.append({**row, "devanagari": cache[row["roman"]]})
    return out, cache, sent


def nebius_rewriter(api_key: str) -> Rewriter:
    """The real rewriter: non-streaming POST /chat/completions, temperature 0, thinking off."""
    client = httpx.Client(
        base_url=BASE_URL, headers={"Authorization": f"Bearer {api_key}"}, timeout=TIMEOUT_S
    )
    extra = EXTRA_BODY.get(MODEL, {"reasoning_effort": "none"})

    def rewrite(roman: str) -> str:
        body = {
            "model": MODEL, "messages": build_rewrite_messages(roman), "max_tokens": MAX_TOKENS,
            "temperature": 0, "stream": False, **extra,
        }  # fmt: skip
        for attempt in range(MAX_RETRIES):
            resp = client.post("/chat/completions", json=body)
            if resp.status_code == 429 and attempt < MAX_RETRIES - 1:
                time.sleep(float(resp.headers.get("retry-after", 5)))
                continue
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
            text = clean_rewrite(resp.json()["choices"][0]["message"]["content"] or "")
            if not text:
                raise RuntimeError("empty rewrite")
            return text
        raise RuntimeError("rate limited")

    return rewrite


# ---------- files ----------


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")


def load_rewrite_cache() -> dict[str, str]:
    return {r["roman"]: r["devanagari"] for r in load_jsonl(REWRITE_CACHE_PATH)}


def save_rewrite_cache(cache: dict[str, str]) -> None:
    rows = [{"roman": k, "devanagari": v, "model": MODEL} for k, v in cache.items()]
    write_jsonl(REWRITE_CACHE_PATH, rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="fake rewrite, no key, no network")
    parser.add_argument("--confirm-paid", action="store_true", help="really call Nebius")
    args = parser.parse_args(argv)

    rows = pick_rows(load_jsonl(LLM_RESULTS_PATH))
    if len(rows) < COUNT:
        print(f"only {len(rows)} usable answers in {LLM_RESULTS_PATH}, need {COUNT}")
        return 1

    if args.dry_run:
        final, _, _ = build_sentences(rows, {}, fake_rewrite)
        write_jsonl(DRYRUN_SENTENCES_PATH, final)
        print(f"dry run: wrote {len(final)} fake rows to {DRYRUN_SENTENCES_PATH}")
        return 0

    cache = load_rewrite_cache()
    print(plan_text(rows, cache))
    needs_request = any(r["roman"] not in cache for r in rows)
    if needs_request and not args.confirm_paid:
        return 0

    rewrite: Rewriter = fake_rewrite  # never called when everything is cached
    if needs_request:
        load_dotenv(BACKEND_DIR / ".env")
        key = os.environ.get("NEBIUS_API_KEY")
        if not key:
            print("NEBIUS_API_KEY is not set in backend/.env")
            return 1
        rewrite = nebius_rewriter(key)
    final, cache, sent = build_sentences(rows, cache, rewrite)
    save_rewrite_cache(cache)
    write_jsonl(SENTENCES_PATH, final)
    print(f"sent {sent} requests; wrote {len(final)} rows to {SENTENCES_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
