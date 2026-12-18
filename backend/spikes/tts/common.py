"""Pure helpers for the TTS ear-test spike (no network, no model, no clock of its own).

Kept separate from the CLIs so they can be unit-tested: a wrong rtf or duration formula would
silently corrupt every latency number, and a wrong response parser would turn a paid request
into an unplayable clip.
"""

from __future__ import annotations

import base64
import binascii
import io
import math
import re
import statistics
import wave
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

PCM_WIDTH_BYTES = 2  # 16-bit signed little-endian mono everywhere in this spike
_SENTENCE_END = re.compile(r"(?<=[.!?\u0964])\s+")  # \u0964 is the Devanagari danda


def first_sentences(text: str, n: int = 2) -> str:
    """First n sentences of an LLM answer, with markdown noise and newlines flattened.

    WHY: the tutor answers are 60-110 words; two sentences (150-300 characters) are enough to
    judge a voice and keep the per-character cloud cost of the ear test tiny.
    """
    flat = re.sub(r"[*#`_>]+", "", text)
    flat = re.sub(r"\s+", " ", flat).strip()
    parts = [p for p in _SENTENCE_END.split(flat) if p]
    return " ".join(parts[:n])


# ---------- audio ----------


def float_to_pcm16(samples: np.ndarray) -> bytes:
    """float32 in [-1, 1] -> 16-bit little-endian PCM bytes (values are clipped, not wrapped)."""
    clipped = np.clip(np.asarray(samples, dtype=np.float32).ravel(), -1.0, 1.0)
    return (clipped * 32767.0).astype("<i2").tobytes()


def pcm_duration_s(num_bytes: int, sample_rate: int) -> float:
    return num_bytes / (PCM_WIDTH_BYTES * sample_rate)


def write_wav(path: Path, pcm: bytes, sample_rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(PCM_WIDTH_BYTES)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)


def wav_duration_s(path: Path) -> float:
    with wave.open(str(path), "rb") as wav:
        return wav.getnframes() / wav.getframerate()


def wav_bytes_to_pcm(data: bytes) -> tuple[bytes, int]:
    """Decode WAV file bytes (e.g. from Sarvam) into (16-bit mono PCM, sample rate)."""
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            if wav.getsampwidth() != PCM_WIDTH_BYTES:
                raise ValueError(f"expected 16-bit WAV, got {wav.getsampwidth() * 8}-bit")
            frames = wav.readframes(wav.getnframes())
            if wav.getnchannels() == 2:  # keep the first channel only; never expected, but safe
                frames = np.frombuffer(frames, "<i2")[::2].tobytes()
            return frames, wav.getframerate()
    except (wave.Error, EOFError) as exc:
        raise ValueError(f"not a valid WAV file: {exc}") from exc


def rtf(total_s: float, audio_s: float) -> float:
    """Real-time factor: synthesis time / audio length. Below 1.0 is faster than real time."""
    return total_s / audio_s if audio_s > 0 else math.inf


def fake_tone_pcm(duration_s: float, sample_rate: int = 22050, hz: float = 220.0) -> bytes:
    """A quiet sine tone, standing in for a cloud voice in --dry-run (never a real clip)."""
    t = np.arange(int(duration_s * sample_rate)) / sample_rate
    return float_to_pcm16(0.2 * np.sin(2 * math.pi * hz * t))


# ---------- provider response parsing ----------


def parse_sarvam_response(payload: Any) -> bytes:
    """Sarvam REST TTS returns {"request_id": ..., "audios": ["<base64 WAV>", ...]}.

    One short text yields one entry; if the API ever splits long text, entries are WAV files
    of the same format, so only the first is used here (our inputs are far below 2500 chars).
    """
    if not isinstance(payload, dict):
        raise ValueError("Sarvam response is not a JSON object")
    audios = payload.get("audios")
    if not isinstance(audios, list) or not audios or not isinstance(audios[0], str):
        raise ValueError("Sarvam response has no 'audios' list with base64 data")
    try:
        return base64.b64decode(audios[0], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"Sarvam audio is not valid base64: {exc}") from exc


@dataclass
class StreamedAudio:
    pcm: bytes
    first_audio_s: float | None
    total_s: float


def collect_pcm_stream(chunks: Iterable[bytes], clock: Callable[[], float]) -> StreamedAudio:
    """Fold a streamed PCM response into bytes plus time to first non-empty chunk.

    `clock` returns seconds since the request was sent (taking it as an argument instead of
    reading time.perf_counter keeps the logic deterministic to test).
    """
    parts: list[bytes] = []
    first: float | None = None
    for chunk in chunks:
        if not chunk:
            continue
        if first is None:
            first = clock()
        parts.append(chunk)
    pcm = b"".join(parts)
    if len(pcm) % PCM_WIDTH_BYTES:  # a dangling half sample would shift the whole clip
        pcm = pcm[: -(len(pcm) % PCM_WIDTH_BYTES)]
    return StreamedAudio(pcm, first, clock())


# ---------- statistics ----------


def _median_p90(values: list[float]) -> tuple[float | None, float | None]:
    if not values:
        return None, None
    return float(statistics.median(values)), float(np.percentile(values, 90))


def summarize(
    records: list[dict[str, Any]], errors: dict[str, int] | None = None
) -> dict[str, dict[str, Any]]:
    """Per-candidate statistics from timing records and this run's error counts."""
    errors = errors or {}
    by_cand: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        by_cand[rec["candidate"]].append(rec)
    out: dict[str, dict[str, Any]] = {}
    for cand in sorted(set(by_cand) | set(errors)):
        recs = by_cand.get(cand, [])
        fa_med, fa_p90 = _median_p90([r["first_audio_s"] for r in recs])
        rtf_med, _ = _median_p90([r["rtf"] for r in recs])
        # characters are billed per request, so count each sentence once (repeat 0 only)
        chars = sum(r["characters"] for r in recs if r.get("repeat", 0) == 0)
        out[cand] = {
            "n": len(recs), "first_audio_med": fa_med, "first_audio_p90": fa_p90,
            "rtf_med": rtf_med, "characters": chars, "errors": errors.get(cand, 0),
        }  # fmt: skip
    return out


def summary_markdown(stats: dict[str, dict[str, Any]], note: str = "") -> str:
    def f(v: float | None, spec: str = ".2f") -> str:
        return "-" if v is None else format(v, spec)

    lines = [
        "# TTS ear-test spike: timing summary",
        "",
        note,
        "",
        "| candidate | n | first audio median (s) | first audio p90 (s) | rtf median "
        "| characters sent | errors |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for cand, s in stats.items():
        lines.append(
            f"| {cand} | {s['n']} | {f(s['first_audio_med'])} | {f(s['first_audio_p90'])} "
            f"| {f(s['rtf_med'], '.3f')} | {s['characters']} | {s['errors']} |"
        )
    return "\n".join(lines) + "\n"
