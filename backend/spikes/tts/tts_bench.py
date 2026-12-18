"""Generate the ear-test sentences with several TTS voices and time them.

  Local Kokoro only (free, real):     uv run python -m spikes.tts.tts_bench --providers kokoro
  Plan for everything (sends nothing keyed):  uv run python -m spikes.tts.tts_bench
  Pipeline test (Kokoro real, cloud voices faked, own output folder):
      uv run python -m spikes.tts.tts_bench --dry-run
  Real, PAID cloud run (needs SARVAM_API_KEY / ELEVENLABS_API_KEY in backend/.env):
      uv run python -m spikes.tts.tts_bench --providers sarvam,elevenlabs --confirm-paid

Money safety (Sarvam and ElevenLabs bill by characters):
  * keyed providers are only called with --confirm-paid; a missing key skips that provider,
  * one request per sentence, no automatic retry of a failed (possibly billed) request,
  * every successful result is cached in results.jsonl and never re-sent,
  * --dry-run replaces the cloud voices with a sine tone and never touches the network.

Kokoro is local (ONNX on CPU): it needs no key and no --confirm-paid. Its model files are
downloaded once into the same cache Pipecat uses (~/.cache/pipecat/kokoro-onnx/).

API details checked against the official docs through Context7 on 2026-12-17 (see report):
  Sarvam    POST https://api.sarvam.ai/text-to-speech, header api-subscription-key, body
            {text, language_code, model, speaker}; reply {"audios": [base64 WAV]}.
            The docs name the field `language_code` (the Python SDK calls it
            target_language_code and sends language_code), so the REST field is used here.
  ElevenLabs POST /v1/text-to-speech/{voice_id}/stream?output_format=pcm_22050, header
            xi-api-key, body {text, model_id, language_code}. UNVERIFIED: that pcm_22050 is
            accepted on this endpoint for your plan and that flash_v2_5 honours language_code
            "hi" (docs say unsupported codes are ignored). Voice id JBFqnCBsd6RMkjVDRZzb is the
            premade voice used in the official examples; UNVERIFIED that it exists for every
            account.
  Kokoro    Kokoro.create(text, voice, speed, lang) phonemizes through espeak-ng, so `lang`
            is an espeak voice name: "hi" for Hindi (pipecat maps Language.HI to "hi"),
            "en-us" for English. Voice names are checked at run time against the voices file.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

from spikes.tts.common import (
    StreamedAudio,
    collect_pcm_stream,
    fake_tone_pcm,
    float_to_pcm16,
    parse_sarvam_response,
    pcm_duration_s,
    rtf,
    summarize,
    summary_markdown,
    wav_bytes_to_pcm,
    write_wav,
)
from spikes.tts.make_sentences import DRYRUN_SENTENCES_PATH, SENTENCES_PATH, load_jsonl

BACKEND_DIR = Path(__file__).resolve().parents[2]
OUTPUT_DIR = BACKEND_DIR / "spikes" / "outputs" / "tts"
DRYRUN_OUTPUT_DIR = OUTPUT_DIR / "dryrun"

PROVIDERS = ("kokoro", "sarvam", "elevenlabs")
KEY_ENV = {"sarvam": "SARVAM_API_KEY", "elevenlabs": "ELEVENLABS_API_KEY"}
SARVAM_URL = "https://api.sarvam.ai/text-to-speech"
ELEVEN_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/stream"
ELEVEN_VOICE_ID = "JBFqnCBsd6RMkjVDRZzb"  # premade "George" from the official examples
ELEVEN_FORMAT, ELEVEN_RATE = "pcm_22050", 22050
KOKORO_SAMPLE_RATE = 24000
REQUEST_TIMEOUT_S = 60.0
FAKE_RATE = 22050
FAKE_SECONDS_PER_CHAR = 0.06


@dataclass(frozen=True)
class Candidate:
    name: str
    provider: str  # kokoro | sarvam | elevenlabs
    text_field: str  # "roman" or "devanagari"
    params: dict[str, Any] = field(default_factory=dict, hash=False)


# ---- candidate config (the only block to edit to add or change a voice) ----
CANDIDATES: tuple[Candidate, ...] = (
    Candidate("kokoro_hf_alpha", "kokoro", "devanagari", {"voice": "hf_alpha", "lang": "hi"}),
    Candidate("kokoro_hm_omega", "kokoro", "devanagari", {"voice": "hm_omega", "lang": "hi"}),
    Candidate("kokoro_af_heart", "kokoro", "roman", {"voice": "af_heart", "lang": "en-us"}),
    Candidate(
        "sarvam_v3", "sarvam", "devanagari",
        {"model": "bulbul:v3", "speaker": "shubh", "language_code": "hi-IN"},
    ),
    Candidate(
        "sarvam_v4_flash", "sarvam", "devanagari",
        {"model": "bulbul:v4-flash", "speaker": "shubh_enhi_ads", "language_code": "hi-IN"},
    ),
    Candidate(
        "elevenlabs_flash", "elevenlabs", "roman",
        {"model_id": "eleven_flash_v2_5", "language_code": "hi", "voice_id": ELEVEN_VOICE_ID},
    ),
    Candidate(
        "elevenlabs_flash_dev", "elevenlabs", "devanagari",
        {"model_id": "eleven_flash_v2_5", "language_code": "hi", "voice_id": ELEVEN_VOICE_ID},
    ),
)  # fmt: skip


@dataclass
class Clip:
    pcm: bytes
    sample_rate: int
    first_audio_s: float
    total_s: float


Synth = Callable[[Candidate, str], Clip]  # (candidate, text) -> Clip


# ---------- planning and gating ----------


def decide_mode(
    cand: Candidate, env: dict[str, str], confirm_paid: bool, dry_run: bool
) -> tuple[str, str]:
    """How a candidate will run: ("real" | "fake" | "skip", reason).

    Kokoro is always real (local). Keyed providers are faked in --dry-run, skipped without a
    key, skipped without --confirm-paid, and only otherwise real.
    """
    if cand.provider == "kokoro":
        return "real", "local"
    if dry_run:
        return "fake", "dry run: sine tone, no network"
    key_name = KEY_ENV[cand.provider]
    if not env.get(key_name):
        return "skip", f"skipped: {key_name} is not set"
    if not confirm_paid:
        return "skip", "not sent: needs --confirm-paid"
    return "real", "paid"


def select(providers: list[str]) -> list[Candidate]:
    return [c for c in CANDIDATES if c.provider in providers]


def plan_text(
    candidates: list[Candidate],
    rows: list[dict[str, Any]],
    cache_keys: set[str],
    env: dict[str, str],
    confirm_paid: bool,
    dry_run: bool,
) -> str:
    lines = ["PLAN (cloud providers bill by characters; Kokoro is local and free).", ""]
    per_provider: dict[str, int] = {}
    for cand in candidates:
        mode, why = decide_mode(cand, env, confirm_paid, dry_run)
        todo = [r for r in rows if f"{cand.name}|{r['id']}|0" not in cache_keys]
        chars = sum(len(r[cand.text_field]) for r in todo)
        if cand.provider != "kokoro" and mode == "real":
            per_provider[cand.provider] = per_provider.get(cand.provider, 0) + chars
        lines.append(f"  {cand.name:<22} {len(todo):>3} requests, {chars:>5} chars  [{mode}] {why}")
    for provider, chars in per_provider.items():
        lines.append(f"  total {provider}: {chars} characters would be billed")
    if any(
        decide_mode(c, env, confirm_paid, dry_run)[1].startswith("not sent") for c in candidates
    ):
        lines += ["", "Add --confirm-paid to send the keyed requests for real."]
    return "\n".join(lines)


# ---------- synthesizers ----------


def sarvam_clip(payload: dict[str, Any], total_s: float) -> Clip:
    """Turn a Sarvam JSON reply into a Clip. Non-streaming: first audio == full synthesis."""
    pcm, rate = wav_bytes_to_pcm(parse_sarvam_response(payload))
    return Clip(pcm, rate, total_s, total_s)


def eleven_clip(streamed: StreamedAudio) -> Clip:
    if streamed.first_audio_s is None or not streamed.pcm:
        raise RuntimeError("ElevenLabs stream returned no audio")
    return Clip(streamed.pcm, ELEVEN_RATE, streamed.first_audio_s, streamed.total_s)


def _http_error(resp: httpx.Response) -> RuntimeError:
    return RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}")


def sarvam_synth(api_key: str) -> Synth:
    client = httpx.Client(timeout=REQUEST_TIMEOUT_S)

    def synth(cand: Candidate, text: str) -> Clip:
        body = {"text": text, **cand.params}
        t0 = time.perf_counter()
        resp = client.post(SARVAM_URL, json=body, headers={"api-subscription-key": api_key})
        total = time.perf_counter() - t0
        if resp.status_code >= 400:
            raise _http_error(resp)
        return sarvam_clip(resp.json(), total)

    return synth


def elevenlabs_synth(api_key: str) -> Synth:
    client = httpx.Client(timeout=REQUEST_TIMEOUT_S)

    def synth(cand: Candidate, text: str) -> Clip:
        params = dict(cand.params)
        url = ELEVEN_URL.format(voice_id=params.pop("voice_id"))
        body = {"text": text, **params}
        t0 = time.perf_counter()
        with client.stream(
            "POST", url, json=body, params={"output_format": ELEVEN_FORMAT},
            headers={"xi-api-key": api_key},
        ) as resp:  # fmt: skip
            if resp.status_code >= 400:
                resp.read()
                raise _http_error(resp)
            streamed = collect_pcm_stream(resp.iter_bytes(), lambda: time.perf_counter() - t0)
        return eleven_clip(streamed)

    return synth


def fake_synth(cand: Candidate, text: str) -> Clip:
    seconds = len(text) * FAKE_SECONDS_PER_CHAR
    return Clip(fake_tone_pcm(seconds, FAKE_RATE), FAKE_RATE, 0.25, 0.25)


class KokoroRunner:
    """Loads Kokoro once (time reported separately) and synthesizes with a given voice."""

    def __init__(self) -> None:
        from kokoro_onnx import Kokoro
        from pipecat.services.kokoro.tts import KOKORO_CACHE_DIR, _ensure_model_files

        model = KOKORO_CACHE_DIR / "kokoro-v1.0.onnx"
        voices = KOKORO_CACHE_DIR / "voices-v1.0.bin"
        t0 = time.perf_counter()
        _ensure_model_files(model, voices)  # downloads on first use only
        self.download_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        self.kokoro = Kokoro(str(model), str(voices))
        self.load_s = time.perf_counter() - t0
        self.model_bytes = model.stat().st_size + voices.stat().st_size

    def has_voice(self, name: str) -> bool:
        return name in self.kokoro.voices

    def synth(self, cand: Candidate, text: str) -> Clip:
        t0 = time.perf_counter()
        audio, rate = self.kokoro.create(
            text, voice=cand.params["voice"], speed=1.0, lang=cand.params["lang"]
        )
        total = time.perf_counter() - t0  # one short text = one batch: first audio == total
        return Clip(float_to_pcm16(audio), rate, total, total)


# ---------- run ----------


def make_record(cand: Candidate, row: dict[str, Any], repeat: int, clip: Clip, mode: str) -> dict:
    audio_s = pcm_duration_s(len(clip.pcm), clip.sample_rate)
    return {
        "key": f"{cand.name}|{row['id']}|{repeat}", "candidate": cand.name, "id": row["id"],
        "repeat": repeat, "characters": len(row[cand.text_field]), "mode": mode,
        "first_audio_s": clip.first_audio_s, "total_s": clip.total_s, "audio_s": audio_s,
        "rtf": rtf(clip.total_s, audio_s), "sample_rate": clip.sample_rate,
    }  # fmt: skip


def run_candidate(
    cand: Candidate,
    rows: list[dict[str, Any]],
    synth: Synth,
    repeats: int,
    cache_keys: set[str],
    out_dir: Path,
    mode: str,
    on_record: Callable[[dict[str, Any]], None],
) -> int:
    """Synthesize every uncached sentence; returns the number of errors (never raises)."""
    errors = 0
    for row in rows:
        for repeat in range(repeats):
            key = f"{cand.name}|{row['id']}|{repeat}"
            if key in cache_keys:
                continue
            try:
                clip = synth(cand, row[cand.text_field])
            except Exception as exc:  # noqa: BLE001 - one bad clip must not stop the run
                errors += 1
                print(f"  ERROR {key}: {str(exc)[:200]}")
                break  # a failed paid request is not retried; move on to the next sentence
            if repeat == 0:
                write_wav(out_dir / "clips" / cand.name / f"{row['id']}.wav", clip.pcm,
                          clip.sample_rate)  # fmt: skip
            on_record(make_record(cand, row, repeat, clip, mode))
            cache_keys.add(key)
    return errors


def load_cache(path: Path) -> list[dict[str, Any]]:
    return load_jsonl(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--providers", default=",".join(PROVIDERS))
    parser.add_argument("--confirm-paid", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--sentences", type=Path, default=None)
    parser.add_argument("--kokoro-repeats", type=int, default=2)
    args = parser.parse_args(argv)

    providers = [p.strip() for p in args.providers.split(",") if p.strip()]
    unknown = set(providers) - set(PROVIDERS)
    if unknown:
        print(f"unknown providers: {sorted(unknown)}; choose from {PROVIDERS}")
        return 2
    sentences_path = args.sentences or (DRYRUN_SENTENCES_PATH if args.dry_run else SENTENCES_PATH)
    rows = load_jsonl(sentences_path)
    if not rows:
        print(f"no sentences in {sentences_path}; run spikes.tts.make_sentences first")
        return 1
    out_dir = DRYRUN_OUTPUT_DIR if args.dry_run else OUTPUT_DIR
    results_path = out_dir / "results.jsonl"

    load_dotenv(BACKEND_DIR / ".env")
    env = dict(os.environ)
    candidates = select(providers)
    records = load_cache(results_path)
    cache_keys = {r["key"] for r in records}
    print(plan_text(candidates, rows, cache_keys, env, args.confirm_paid, args.dry_run))

    errors: dict[str, int] = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    kokoro: KokoroRunner | None = None
    with results_path.open("a", encoding="utf-8") as sink:

        def on_record(rec: dict[str, Any]) -> None:
            records.append(rec)
            sink.write(json.dumps(rec, ensure_ascii=False) + "\n")
            sink.flush()

        for cand in candidates:
            mode, why = decide_mode(cand, env, args.confirm_paid, args.dry_run)
            if mode == "skip":
                print(f"{cand.name}: {why}")
                continue
            repeats = args.kokoro_repeats if cand.provider == "kokoro" else 1
            if cand.provider == "kokoro":
                if kokoro is None:
                    kokoro = KokoroRunner()
                    print(
                        f"Kokoro: files {kokoro.model_bytes / 1e6:.0f} MB, download "
                        f"{kokoro.download_s:.1f}s, load {kokoro.load_s:.2f}s"
                    )
                if not kokoro.has_voice(cand.params["voice"]):
                    print(f"{cand.name}: voice {cand.params['voice']} not in voices file")
                    errors[cand.name] = len(rows)
                    continue
                synth: Synth = kokoro.synth
                synth(cand, rows[0][cand.text_field])  # warm-up, not timed or saved
            elif mode == "fake":
                synth = fake_synth
            elif cand.provider == "sarvam":
                synth = sarvam_synth(env[KEY_ENV["sarvam"]])
            else:
                synth = elevenlabs_synth(env[KEY_ENV["elevenlabs"]])
            print(f"{cand.name}: running ({mode})")
            errors[cand.name] = run_candidate(
                cand, rows, synth, repeats, cache_keys, out_dir, mode, on_record
            )

    names = {c.name for c in candidates}
    stats = summarize([r for r in records if r["candidate"] in names], errors)
    note = "Dry run: cloud rows are fake tones." if args.dry_run else ""
    (out_dir / "summary.md").write_text(summary_markdown(stats, note), "utf-8")
    print(summary_markdown(stats, note))
    return 0


if __name__ == "__main__":
    sys.exit(main())
