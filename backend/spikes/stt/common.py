"""Pure helpers for the speech-to-text spike (no network, no files).

Kept separate from the CLIs so they can be unit-tested: a wrong error-rate
formula or SNR mix would silently corrupt every number in the benchmark.
"""

from __future__ import annotations

import unicodedata

import jiwer
import numpy as np

# Apostrophes are dropped (not turned into spaces) so "I'm" -> "im", not "i m".
_APOSTROPHES = {"'", "’", "ʼ"}

_SCRIPT_RANGES: dict[str, tuple[tuple[int, int], ...]] = {
    "arabic": ((0x0600, 0x06FF), (0x0750, 0x077F), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF)),
    "devanagari": ((0x0900, 0x097F),),
}


def normalize_text(s: str) -> str:
    """Lowercase, drop punctuation, collapse whitespace; keep letters/digits/marks of any script.

    WHY: Whisper and the dataset references disagree on casing and punctuation
    (e.g. Urdu full stop U+06D4), which must not count as recognition errors.
    Combining marks (category M) are kept because Devanagari vowel signs and
    Arabic-script diacritics are part of the word, not punctuation.
    """
    s = unicodedata.normalize("NFC", s).lower()
    out: list[str] = []
    for ch in s:
        if ch in _APOSTROPHES:
            continue
        if unicodedata.category(ch)[0] in "LNM":
            out.append(ch)
        else:
            out.append(" ")
    return " ".join("".join(out).split())


def wer(ref: str, hyp: str) -> float:
    """Word error rate on normalized text. Empty reference -> 0.0 if hyp empty else 1.0."""
    ref_n, hyp_n = normalize_text(ref), normalize_text(hyp)
    if not ref_n:
        return 0.0 if not hyp_n else 1.0
    return float(jiwer.wer(ref_n, hyp_n))


def cer(ref: str, hyp: str) -> float:
    """Character error rate on normalized text (spaces count as characters).

    CER is the main metric for Urdu/Hindi/Hinglish because spelling and word
    boundaries vary there, and one small spelling difference would make a whole
    word wrong in WER.
    """
    ref_n, hyp_n = normalize_text(ref), normalize_text(hyp)
    if not ref_n:
        return 0.0 if not hyp_n else 1.0
    return float(jiwer.cer(ref_n, hyp_n))


def _script_of(ch: str) -> str:
    code = ord(ch)
    for name, ranges in _SCRIPT_RANGES.items():
        if any(lo <= code <= hi for lo, hi in ranges):
            return name
    if unicodedata.name(ch, "").startswith("LATIN"):
        return "latin"
    return "other"


def script_profile(text: str) -> dict[str, float]:
    """Fraction of letters that are Latin / Arabic-script (Urdu) / Devanagari / other.

    WHY: Hinglish can be written in Roman letters or Devanagari, and Whisper
    may answer in either; the product needs to know which script comes back.
    """
    counts = {"latin": 0, "arabic": 0, "devanagari": 0, "other": 0}
    for ch in text:
        if ch.isalpha():
            counts[_script_of(ch)] += 1
    total = sum(counts.values())
    if total == 0:
        return {k: 0.0 for k in counts}
    return {k: v / total for k, v in counts.items()}


def mix_at_snr(
    clean: np.ndarray, noise: np.ndarray, snr_db: float, rng: np.random.Generator
) -> np.ndarray:
    """Mix noise into clean speech so that 10*log10(P_clean / P_noise) == snr_db.

    The noise is rotated by a random offset and tiled/cropped to the clean
    length (so different clips hear different parts of the recording), scaled to
    the target power, then added. If the sum would clip, the whole mix is scaled
    down; that keeps the SNR (both parts shrink equally) and avoids distortion.
    """
    if len(noise) == 0 or len(clean) == 0:
        raise ValueError("clean and noise must be non-empty")
    noise = np.roll(noise, int(rng.integers(0, len(noise))))
    reps = -(-len(clean) // len(noise))  # ceiling division
    noise = np.tile(noise, reps)[: len(clean)]

    p_clean = float(np.mean(clean**2))
    p_noise = float(np.mean(noise**2))
    if p_noise == 0.0 or p_clean == 0.0:
        raise ValueError("clean or noise segment is silent; SNR is undefined")
    scale = np.sqrt(p_clean / (p_noise * 10 ** (snr_db / 10)))
    mixed = clean + noise * scale

    peak = float(np.max(np.abs(mixed)))
    if peak > 0.99:
        mixed = mixed * (0.99 / peak)
    return mixed
