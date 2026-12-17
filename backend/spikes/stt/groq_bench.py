"""Benchmark hosted Whisper (Groq, and Cloudflare Workers AI) on the public test set.

Real run (keys in backend/.env):
  uv run python -m spikes.stt.groq_bench [--providers groq,cloudflare]
  Groq needs GROQ_API_KEY; Cloudflare needs CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN.
  A provider whose variables are missing is skipped with a one-line message.
Pipeline test without a key or network:          uv run python -m spikes.stt.groq_bench --dry-run

Groq's free tier allows 10 requests/minute and 100 requests/day PER MODEL, so:
  * requests are spaced >= 6.5 s apart per model,
  * every successful result is cached in results.jsonl and never re-sent,
  * a daily-limit 429 stops that model's run but keeps everything gathered so far.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import numpy as np
from dotenv import load_dotenv

from spikes.stt.common import cer, script_profile, wer

BACKEND_DIR = Path(__file__).resolve().parents[2]
INPUT_DIR = BACKEND_DIR / "spikes" / "inputs" / "stt"
OUTPUT_DIR = BACKEND_DIR / "spikes" / "outputs" / "stt"

TURBO = "whisper-large-v3-turbo"
LARGE = "whisper-large-v3"
STYLE_PROMPT = (
    "Transcribe in English letters (Roman Urdu / Hinglish). "
    "Example: yeh concept samajh nahi aaya, CAC aur LTV ka difference kya hai?"
)
CF_TURBO = "@cf/openai/whisper-large-v3-turbo"
CF_URL = "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
CF_MIN_INTERVAL_S = 1.0  # Cloudflare's limits are far higher than Groq's
CF_TIMEOUT_S = 120.0
PROVIDERS = ("groq", "cloudflare")
PROMPT_LANGS = {"ur", "hi", "hinglish"}
MIN_INTERVAL_S = 6.5  # 10 requests/minute limit, with a safety margin
DAILY_RETRY_AFTER_S = 120  # a Retry-After beyond this means "daily limit", not "slow down"
MAX_429_RETRIES = 3
FAKE_LATENCY_S = 0.25

# (clip, model, variant) -> (text, latency in seconds of the successful request)
Transcriber = Callable[[dict[str, Any], str, str], tuple[str, float]]
MIN_INTERVAL_BY_PROVIDER = {"groq": MIN_INTERVAL_S, "cloudflare": CF_MIN_INTERVAL_S}


class DailyLimitError(Exception):
    """Raised when a provider says the per-day quota for a model is used up."""


class CloudflareRateLimit(Exception):  # noqa: N818 - mirrors groq.RateLimitError semantics
    """HTTP 429 from Cloudflare, carrying the Retry-After value (seconds)."""

    def __init__(self, message: str, retry_after: float) -> None:
        super().__init__(message)
        self.retry_after = retry_after


@dataclass(frozen=True)
class Job:
    clip: dict[str, Any]
    model: str
    variant: str  # "auto" (language auto-detected) or "prompt" (style prompt added)
    provider: str = "groq"

    @property
    def key(self) -> str:
        # Groq keys keep their original format so old cache lines stay valid.
        base = f"{self.clip['id']}|{self.model}|{self.variant}"
        return base if self.provider == "groq" else f"{self.provider}|{base}"


def plan_jobs(clips: list[dict[str, Any]], providers: tuple[str, ...] = ("groq",)) -> list[Job]:
    """Order matters: the cheaper-to-lose runs go last if a daily limit cuts things short."""
    prompt_clips = [c for c in clips if c["language"] in PROMPT_LANGS]
    jobs: list[Job] = []
    if "groq" in providers:
        jobs += (
            [Job(c, TURBO, "auto") for c in clips]
            + [Job(c, TURBO, "prompt") for c in prompt_clips]
            + [Job(c, LARGE, "auto") for c in clips]
        )
    if "cloudflare" in providers:
        jobs += [Job(c, CF_TURBO, "auto", "cloudflare") for c in clips] + [
            Job(c, CF_TURBO, "prompt", "cloudflare") for c in prompt_clips
        ]
    return jobs


# ---------- transcribers ----------


def make_fake_transcriber() -> Transcriber:
    """Return the reference with one word dropped and one swapped, to exercise the scoring code."""

    def fake(clip: dict[str, Any], model: str, variant: str) -> tuple[str, float]:
        words = clip["reference"].split()
        if len(words) > 3:
            del words[2]
            words[0] = words[0] + "x"
        return " ".join(words), FAKE_LATENCY_S

    return fake


def make_groq_transcriber(api_key: str) -> Transcriber:
    from groq import Groq

    client = Groq(api_key=api_key, max_retries=0)  # we handle 429/Retry-After ourselves

    def transcribe(clip: dict[str, Any], model: str, variant: str) -> tuple[str, float]:
        data = (INPUT_DIR / clip["wav"]).read_bytes()
        kwargs: dict[str, Any] = {"temperature": 0.0, "response_format": "json"}
        if variant == "prompt":
            kwargs["prompt"] = STYLE_PROMPT
        t0 = time.perf_counter()  # wall clock: request sent -> response received
        result = client.audio.transcriptions.create(
            file=(Path(clip["wav"]).name, data), model=model, **kwargs
        )
        return result.text, time.perf_counter() - t0

    return transcribe


def build_cloudflare_body(audio: bytes, variant: str) -> dict[str, Any]:
    """Request body per the Workers AI docs: `audio` is a base64 string.

    Like the Groq path, "auto" sends no language; "prompt" adds the style prompt
    (`initial_prompt` on Cloudflare, `prompt` on Groq).
    """
    body: dict[str, Any] = {"audio": base64.b64encode(audio).decode("ascii"), "task": "transcribe"}
    if variant == "prompt":
        body["initial_prompt"] = STYLE_PROMPT
    return body


def parse_cloudflare_response(status: int, payload: Any, headers: Any = None) -> str:
    """Return the transcript from a Workers AI REST response or raise a clear error.

    Success shape: {"success": true, "errors": [], "result": {"text": "..."}}.
    """
    if status == 429:
        retry_after = float((headers or {}).get("retry-after", CF_MIN_INTERVAL_S * 5))
        raise CloudflareRateLimit(f"HTTP 429: {_cf_errors(payload)}", retry_after)
    if status != 200 or not isinstance(payload, dict) or not payload.get("success"):
        raise RuntimeError(f"Cloudflare HTTP {status}: {_cf_errors(payload)}")
    text = (payload.get("result") or {}).get("text")
    if not isinstance(text, str):
        raise RuntimeError("Cloudflare response has no result.text")
    return text.strip()


def _cf_errors(payload: Any) -> str:
    if isinstance(payload, dict):
        errs = payload.get("errors") or []
        msgs = [f"{e.get('code')}: {e.get('message')}" for e in errs if isinstance(e, dict)]
        if msgs:
            return "; ".join(msgs)[:250]
    return "no error detail"


def make_cloudflare_transcriber(account_id: str, api_token: str) -> Transcriber:
    client = httpx.Client(headers={"Authorization": f"Bearer {api_token}"}, timeout=CF_TIMEOUT_S)

    def transcribe(clip: dict[str, Any], model: str, variant: str) -> tuple[str, float]:
        body = build_cloudflare_body((INPUT_DIR / clip["wav"]).read_bytes(), variant)
        url = CF_URL.format(account_id=account_id, model=model)
        t0 = time.perf_counter()  # HTTP call only
        resp = client.post(url, json=body)
        latency = time.perf_counter() - t0
        try:
            payload = resp.json()
        except ValueError:
            payload = None
        return parse_cloudflare_response(resp.status_code, payload, resp.headers), latency

    return transcribe


# ---------- running ----------


def load_cache(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return {r["key"]: r for r in map(json.loads, lines)}


def append_cache(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def send_with_rate_limit_handling(transcribe: Transcriber, job: Job) -> tuple[str, float]:
    """Call Groq; on a short 429 wait Retry-After and retry, on a daily 429 raise DailyLimitError.

    Latency is measured inside the transcriber, so 429 waits never inflate it.
    """
    from groq import RateLimitError

    for attempt in range(MAX_429_RETRIES + 1):
        try:
            return transcribe(job.clip, job.model, job.variant)
        except (RateLimitError, CloudflareRateLimit) as exc:
            if isinstance(exc, CloudflareRateLimit):
                retry_after = exc.retry_after
            else:
                retry_after = float(exc.response.headers.get("retry-after", MIN_INTERVAL_S))
            low = str(exc).lower()
            per_day = any(w in low for w in ("per day", "rpd", "daily", "neurons"))
            if per_day or retry_after > DAILY_RETRY_AFTER_S or attempt == MAX_429_RETRIES:
                raise DailyLimitError(str(exc)) from exc
            print(f"  429 for {job.model}; waiting {retry_after:.0f}s (Retry-After)")
            time.sleep(retry_after + 0.5)
    raise AssertionError("unreachable")


def run_jobs(
    jobs: list[Job],
    transcribe: Transcriber | dict[str, Transcriber],
    cache_path: Path,
    max_requests: int,
    dry_run: bool,
) -> dict[str, Any]:
    """Send uncached jobs, honouring per-model spacing and budget. Returns run statistics."""
    cache = load_cache(cache_path)
    sent: dict[str, int] = defaultdict(int)
    stopped: set[str] = set()
    last_sent: dict[str, float] = {}
    errors = 0
    for job in jobs:
        if job.key in cache or job.model in stopped:
            continue
        if sent[job.model] >= max_requests:
            if job.model not in stopped:
                print(f"Budget of {max_requests} requests reached for {job.model}; skipping rest.")
                stopped.add(job.model)
            continue
        if not dry_run:
            interval = MIN_INTERVAL_BY_PROVIDER.get(job.provider, MIN_INTERVAL_S)
            wait = last_sent.get(job.model, 0.0) + interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
        last_sent[job.model] = time.monotonic()
        sent[job.model] += 1
        error, text, latency = None, "", 0.0
        try:
            fn = transcribe[job.provider] if isinstance(transcribe, dict) else transcribe
            text, latency = fn(job.clip, job.model, job.variant)
        except DailyLimitError as exc:
            print(f"Daily limit hit for {job.model}: {exc}. Keeping results so far.")
            stopped.add(job.model)
            continue
        except Exception as exc:  # noqa: BLE001 - one bad clip must not kill the whole run
            error = f"{type(exc).__name__}: {exc}"[:300]
        if error:
            errors += 1
            print(f"  ERROR {job.key}: {error}")
            continue  # errors are not cached, so a re-run retries them
        record = {
            "key": job.key, "clip_id": job.clip["id"], "provider": job.provider,
            "model": job.model, "variant": job.variant,
            "text": text, "latency_s": round(latency, 3), "audio_s": job.clip["duration_s"],
            "script": script_profile(text), "dry_run": dry_run,
        }  # fmt: skip
        append_cache(cache_path, record)
        cache[job.key] = record
        print(f"  {job.key}: {latency:.2f}s")
    return {"sent": dict(sent), "stopped": sorted(stopped), "errors": errors}


# ---------- summary ----------


def group_label(clip: dict[str, Any]) -> str:
    label = f"{clip['language']}/{clip['condition']}"
    return f"{label}@{clip['snr_db']}dB" if clip.get("snr_db") is not None else label


def _mean_script(items: list[dict[str, Any]]) -> Callable[[str], float]:
    return lambda k: statistics.fmean(i["script"][k] for i in items)


def build_summary(
    clips: list[dict[str, Any]], cache: dict[str, dict[str, Any]], stats: dict[str, Any], dry: bool
) -> str:
    by_id = {c["id"]: c for c in clips}
    rows: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for rec in cache.values():
        clip = by_id.get(rec["clip_id"])
        if clip is None or rec.get("dry_run", False) != dry:
            continue
        ref = clip["reference"]
        rows[(rec.get("provider", "groq"), rec["model"], rec["variant"], group_label(clip))].append(
            {**rec, "wer": wer(ref, rec["text"]), "cer": cer(ref, rec["text"])}
        )
    lines = [
        f"# STT benchmark (Groq, Cloudflare){' (DRY RUN: fake transcriber)' if dry else ''}",
        "",
    ]
    lines.append("Main metric: CER for ur/hi/hinglish (spelling and script vary), WER for en.")
    lines.append(
        "Hinglish references are Devanagari, so Roman-letter output scores badly on CER even "
        "when the words are right; check the script columns."
    )
    lines += [
        "",
        "| provider | model | variant | group | n | WER | CER | lat med s | lat p90 s "
        "| latin | arabic | devanagari |",
    ]
    lines.append("|---|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|")
    for (provider, model, variant, group), items in sorted(rows.items()):
        lat = [i["latency_s"] for i in items]
        mean = _mean_script(items)
        lines.append(
            f"| {provider} | {model} | {variant} | {group} | {len(items)} "
            f"| {statistics.fmean(i['wer'] for i in items):.3f} "
            f"| {statistics.fmean(i['cer'] for i in items):.3f} "
            f"| {statistics.median(lat):.2f} | {float(np.percentile(lat, 90)):.2f} "
            f"| {mean('latin'):.0%} | {mean('arabic'):.0%} | {mean('devanagari'):.0%} |"
        )
    totals: dict[str, int] = defaultdict(int)
    for rec in cache.values():
        if rec.get("dry_run", False) == dry:
            totals[rec["model"]] += 1
    lines += [
        "",
        "Cached results per model (all runs): "
        + ", ".join(f"{m}: {n}" for m, n in sorted(totals.items())),
    ]
    lines.append(
        f"Requests sent this run: {stats['sent']}; stopped early: "
        f"{stats['stopped'] or 'no'}; errors: {stats['errors']}"
    )
    return "\n".join(lines) + "\n"  # fmt: skip


# ---------- CLI ----------


def build_transcribers(
    providers: tuple[str, ...], dry_run: bool, env: Any = None
) -> tuple[dict[str, Transcriber], tuple[str, ...]]:
    """Return a transcriber per usable provider; skip providers with missing env vars."""
    if dry_run:
        fake = make_fake_transcriber()
        return {p: fake for p in providers}, providers
    load_dotenv(BACKEND_DIR / ".env")
    env = os.environ if env is None else env
    out: dict[str, Transcriber] = {}
    if "groq" in providers:
        key = env.get("GROQ_API_KEY", "").strip()
        if key:
            base = make_groq_transcriber(key)

            def groq_fn(clip: dict[str, Any], model: str, variant: str) -> tuple[str, float]:
                return send_with_rate_limit_handling(base, Job(clip, model, variant))

            out["groq"] = groq_fn
        else:
            print("Skipping groq: GROQ_API_KEY is missing in backend/.env.")
    if "cloudflare" in providers:
        acct = env.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
        token = env.get("CLOUDFLARE_API_TOKEN", "").strip()
        if acct and token:
            cf = make_cloudflare_transcriber(acct, token)

            def cf_fn(clip: dict[str, Any], model: str, variant: str) -> tuple[str, float]:
                return send_with_rate_limit_handling(cf, Job(clip, model, variant, "cloudflare"))

            out["cloudflare"] = cf_fn
        else:
            print(
                "Skipping cloudflare: CLOUDFLARE_ACCOUNT_ID and/or CLOUDFLARE_API_TOKEN "
                "missing in backend/.env."
            )
    return out, tuple(p for p in providers if p in out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="fake transcriber; no key, no network")
    ap.add_argument(
        "--providers", default=",".join(PROVIDERS), help="comma list of: groq, cloudflare"
    )
    ap.add_argument(
        "--max-requests", type=int, default=60, help="new requests per model (default 60)"
    )
    args = ap.parse_args(argv)

    manifest = INPUT_DIR / "manifest.jsonl"
    if not manifest.exists():
        print("No test set found. Run first:  uv run python -m spikes.stt.fetch_data")
        return 1
    clips = [
        json.loads(ln) for ln in manifest.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]

    providers = tuple(p.strip() for p in args.providers.split(",") if p.strip())
    unknown = [p for p in providers if p not in PROVIDERS]
    if unknown or not providers:
        print(f"Unknown --providers {unknown or args.providers!r}; choose from {PROVIDERS}.")
        return 1
    transcriber, providers = build_transcribers(providers, args.dry_run)
    if not transcriber:
        print("No provider is usable. Fix the keys in backend/.env or use --dry-run.")
        return 1

    suffix = "_dryrun" if args.dry_run else ""
    cache_path = OUTPUT_DIR / f"results{suffix}.jsonl"
    stats = run_jobs(
        plan_jobs(clips, providers), transcriber, cache_path, args.max_requests, args.dry_run
    )
    summary = build_summary(clips, load_cache(cache_path), stats, args.dry_run)
    (OUTPUT_DIR / f"summary{suffix}.md").write_text(summary, encoding="utf-8")
    print("\n" + summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
