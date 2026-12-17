"""Build the public STT test set under backend/spikes/inputs/stt/ (git-ignored).

Run from backend/:  uv run python -m spikes.stt.fetch_data

Everything is idempotent: existing WAVs, the noise file and manifest entries
are reused. No personal recordings are used (Amendment 1 of the Step 000 plan).
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import soundfile as sf

from spikes.stt.common import mix_at_snr, script_profile

BACKEND_DIR = Path(__file__).resolve().parents[2]
OUT_DIR = BACKEND_DIR / "spikes" / "inputs" / "stt"
WAV_DIR = OUT_DIR / "wav"
NOISE_DIR = OUT_DIR / "noise"
MANIFEST = OUT_DIR / "manifest.jsonl"

HF_ROWS = "https://datasets-server.huggingface.co/rows"
NOISE_ZIP_URL = "https://zenodo.org/api/records/1227121/files/STRAFFIC_16k.zip/content"
NOISE_WAV = NOISE_DIR / "straffic_16k_ch01.wav"
SNRS_DB = (10, 5)
SEED = 20261217
MAX_CLIP_S = 20.0  # keeps each request small; Groq audio-seconds limits are tight

FFMPEG_FALLBACK = (
    r"C:\Users\User\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin\ffmpeg.exe"
)

FLEURS_URL = "https://huggingface.co/datasets/google/fleurs"
HINGLISH_URL = "https://huggingface.co/datasets/addyo07/noisy-hinglish-asr"


def find_ffmpeg() -> str:
    """Env var FFMPEG_PATH, then PATH, then the known WinGet install location."""
    for candidate in (os.environ.get("FFMPEG_PATH"), shutil.which("ffmpeg"), FFMPEG_FALLBACK):
        if candidate and Path(candidate).exists():
            return candidate
    sys.exit("ffmpeg not found. Install it or set FFMPEG_PATH to ffmpeg.exe.")


def http_get(url: str, params: dict[str, Any] | None = None, retries: int = 4) -> httpx.Response:
    """GET with retries and a clear error; the HF/Zenodo endpoints occasionally return 5xx/429."""
    last: Exception | None = None
    for attempt in range(retries):
        try:
            resp = httpx.get(url, params=params, timeout=120, follow_redirects=True)
            if resp.status_code in (429, 500, 502, 503, 504):
                raise httpx.HTTPStatusError(
                    f"HTTP {resp.status_code}", request=resp.request, response=resp
                )
            resp.raise_for_status()
            return resp
        except httpx.HTTPError as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    sys.exit(f"Network error fetching {url.split('?')[0]}: {last}")


def to_wav_16k_mono(data: bytes, out: Path, ffmpeg: str) -> float:
    """Decode any audio bytes to a 16 kHz mono 16-bit WAV (what Whisper expects); return seconds."""
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", "pipe:0", "-ar", "16000", "-ac", "1", str(out)]
    proc = subprocess.run(cmd, input=data, capture_output=True, check=False)
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed for {out.name}: {proc.stderr.decode(errors='replace')[:300]}")
    info = sf.info(str(out))
    return info.frames / info.samplerate


def fetch_rows(dataset: str, config: str, split: str, length: int) -> list[dict[str, Any]]:
    params = {"dataset": dataset, "config": config, "split": split, "offset": 0, "length": length}
    return [r["row"] for r in http_get(HF_ROWS, params).json()["rows"]]


def entry(**kw: Any) -> dict[str, Any]:
    """One manifest line. Paths are stored relative to the stt input dir (portable)."""
    return {"snr_db": None, **kw}


def read_tsv(url: str) -> dict[str, str]:
    """FLEURS test.tsv: columns are id, file_name, raw_transcription, transcription, ...

    Returns {file_name: raw_transcription}. `raw_transcription` keeps punctuation
    and casing; normalize_text() handles that at scoring time.
    """
    text = http_get(url).content.decode("utf-8")
    refs = {}
    for line in text.splitlines():
        cols = line.split("\t")
        if len(cols) >= 4:
            refs[cols[1]] = cols[2]
    return refs


def stream_first_wavs(url: str, wanted: set[str], n: int) -> list[tuple[str, bytes]]:
    """Stream a .tar.gz and stop after n wanted WAVs, so only the first few MB are downloaded.

    WHY: the HF datasets-server API refuses en_us/hi_in (scan-size limit) and the
    parquet files are 300-400 MB; the original tarballs stream in order, so
    reading the head of the archive is cheap.
    """
    found: list[tuple[str, bytes]] = []
    try:
        with httpx.stream("GET", url, timeout=300, follow_redirects=True) as resp:
            resp.raise_for_status()
            stream = _IterReader(resp.iter_bytes(1 << 16))
            with tarfile.open(fileobj=stream, mode="r|gz") as tar:  # type: ignore[arg-type]
                for member in tar:
                    name = Path(member.name).name
                    if member.isfile() and name in wanted:
                        fh = tar.extractfile(member)
                        if fh is not None:
                            found.append((name, fh.read()))
                    if len(found) == n:
                        break
    except httpx.HTTPError as exc:
        sys.exit(f"Network error streaming {url}: {exc}")
    if len(found) < n:
        sys.exit(f"Only found {len(found)}/{n} clips in {url}")
    return found


class _IterReader:
    """Minimal file-like wrapper so tarfile can read from an HTTP byte iterator."""

    def __init__(self, it: Any) -> None:
        self._it, self._buf = it, b""

    def read(self, size: int = -1) -> bytes:
        while size < 0 or len(self._buf) < size:
            try:
                self._buf += next(self._it)
            except StopIteration:
                break
        if size < 0:
            data, self._buf = self._buf, b""
        else:
            data, self._buf = self._buf[:size], self._buf[size:]
        return data


def build_fleurs(lang_cfg: str, lang: str, n: int, ffmpeg: str, have: dict[str, Any]) -> list[dict]:
    """First n FLEURS test clips for a language, streamed from the original tarball."""
    base = f"https://huggingface.co/datasets/google/fleurs/resolve/main/data/{lang_cfg}"
    ids = [f"fleurs_{lang_cfg}_{i:03d}" for i in range(n)]
    if all(i in have and (WAV_DIR / f"{i}.wav").exists() for i in ids):
        return [have[i] for i in ids]
    refs = read_tsv(f"{base}/test.tsv")
    clips = stream_first_wavs(f"{base}/audio/test.tar.gz", set(refs), n)
    out = []
    for cid, (fname, audio) in zip(ids, clips, strict=True):
        dur = to_wav_16k_mono(audio, WAV_DIR / f"{cid}.wav", ffmpeg)
        out.append(
            entry(
                id=cid, source="fleurs", language=lang, condition="clean",
                reference=refs[fname], wav=f"wav/{cid}.wav",
                duration_s=round(dur, 2), license="CC-BY-4.0",
                source_url=f"{FLEURS_URL} (config {lang_cfg}, split test, file {fname})",
            )
        )  # fmt: skip
    return out


def build_hinglish_split(
    split: str, prefix: str, lang: str, condition: str, n: int, ffmpeg: str, have: dict[str, Any]
) -> list[dict]:
    """noisy-hinglish-asr rows embed the WAV as base64; take the first n short clips."""
    out: list[dict] = []
    rows = fetch_rows("addyo07/noisy-hinglish-asr", "golden_v1", split, length=n * 4)
    for row in rows:
        if len(out) == n:
            break
        if not (0.5 < float(row["duration_s"]) <= MAX_CLIP_S) or not row["transcription"].strip():
            continue
        cid = f"{prefix}_{len(out):03d}"
        wav = WAV_DIR / f"{cid}.wav"
        if cid in have and wav.exists():
            out.append(have[cid])
            continue
        unit = row["unit_id"] or row["clip_sha256"][:12]
        raw = row["audio"]["bytes"]
        data = base64.b64decode(raw) if isinstance(raw, str) else bytes(raw)
        dur = to_wav_16k_mono(data, wav, ffmpeg)
        out.append(
            entry(
                id=cid, source=prefix, language=lang, condition=condition,
                reference=row["transcription"], wav=f"wav/{cid}.wav",
                duration_s=round(dur, 2), license="Apache-2.0 (dataset card label)",
                source_url=f"{HINGLISH_URL} (split {split}, unit {unit})",
            )
        )  # fmt: skip
    if len(out) < n:
        sys.exit(f"Only found {len(out)}/{n} usable clips in {split}")
    return out


def ensure_noise(ffmpeg: str) -> Path:
    """Download DEMAND STRAFFIC (16 kHz, street traffic) and keep one channel as a mono WAV."""
    if NOISE_WAV.exists():
        return NOISE_WAV
    NOISE_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = NOISE_DIR / "STRAFFIC_16k.zip"
    if not zip_path.exists():
        print("Downloading DEMAND STRAFFIC_16k.zip (~119 MB)...")
        with httpx.stream("GET", NOISE_ZIP_URL, timeout=300, follow_redirects=True) as r:
            r.raise_for_status()
            with zip_path.open("wb") as f:
                for chunk in r.iter_bytes(1 << 20):
                    f.write(chunk)
    with zipfile.ZipFile(zip_path) as zf:
        wavs = sorted(n for n in zf.namelist() if n.lower().endswith(".wav"))
        if not wavs:
            sys.exit("No WAV inside STRAFFIC_16k.zip")
        member = wavs[0]  # DEMAND channel 01; every channel is the same scene
        to_wav_16k_mono(zf.read(member), NOISE_WAV, ffmpeg)
    zip_path.unlink()
    print(f"Noise channel extracted from {member}")
    return NOISE_WAV


def build_noisy(clean: list[dict], ffmpeg: str, have: dict[str, Any]) -> list[dict]:
    """1 en + 1 ur + 1 hinglish clean clip, each mixed at every SNR in SNRS_DB (6 clips)."""
    firsts = [
        next(c for c in clean if c["source"] == "fleurs" and c["language"] == "en"),
        next(c for c in clean if c["source"] == "fleurs" and c["language"] == "ur"),
        next(c for c in clean if c["source"] == "hinglish_clean"),
    ]
    noise_path = ensure_noise(ffmpeg)
    rng = np.random.default_rng(SEED)  # fixed seed: same offsets on every machine
    noise, _ = sf.read(str(noise_path), dtype="float32")
    out = []
    for base in firsts:
        speech, sr = sf.read(str(OUT_DIR / base["wav"]), dtype="float32")
        for snr in SNRS_DB:
            cid = f"{base['id']}_snr{snr}"
            wav = WAV_DIR / f"{cid}.wav"
            mixed = mix_at_snr(speech, noise, float(snr), rng)  # always draw -> stable rng stream
            if cid in have and wav.exists():
                out.append(have[cid])
                continue
            sf.write(str(wav), mixed, sr, subtype="PCM_16")
            out.append(
                entry(
                    id=cid, source="demand_mix", language=base["language"], condition="noisy",
                    snr_db=snr, reference=base["reference"], wav=f"wav/{cid}.wav",
                    duration_s=base["duration_s"],
                    license="CC-BY-4.0 (DEMAND noise) + " + base["license"],
                    source_url=f"mix of {base['id']} and DEMAND STRAFFIC (https://zenodo.org/records/1227121)",
                )
            )  # fmt: skip
    return out


def load_manifest() -> dict[str, Any]:
    if not MANIFEST.exists():
        return {}
    lines = MANIFEST.read_text(encoding="utf-8").splitlines()
    return {e["id"]: e for e in map(json.loads, filter(None, lines))}


def main() -> None:
    ffmpeg = find_ffmpeg()
    WAV_DIR.mkdir(parents=True, exist_ok=True)
    have = load_manifest()
    clean: list[dict] = []
    clean += build_fleurs("en_us", "en", 6, ffmpeg, have)
    clean += build_fleurs("ur_pk", "ur", 6, ffmpeg, have)
    clean += build_fleurs("hi_in", "hi", 4, ffmpeg, have)
    clean += build_hinglish_split(
        "hinglish_clean", "hinglish_clean", "hinglish", "clean", 8, ffmpeg, have
    )
    chime = build_hinglish_split(
        "en_real_noisy_chime6", "chime6", "en", "real_noisy", 4, ffmpeg, have
    )
    noisy = build_noisy(clean, ffmpeg, have)
    entries = clean + chime + noisy
    MANIFEST.write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in entries) + "\n", encoding="utf-8"
    )
    print_summary(entries)


def print_summary(entries: list[dict]) -> None:
    groups: dict[tuple, list[dict]] = {}
    for e in entries:
        key = (e["source"], e["language"], e["condition"], e["snr_db"])
        groups.setdefault(key, []).append(e)
    print(f"\n{'source':<16}{'lang':<10}{'condition':<12}{'snr':<5}{'n':>3}{'sec':>8}")
    for (src, lang, cond, snr), items in groups.items():
        sec = sum(i["duration_s"] for i in items)
        print(
            f"{src:<16}{lang:<10}{cond:<12}{snr if snr is not None else '-':<5}"
            f"{len(items):>3}{sec:>8.1f}"
        )
    size = sum((OUT_DIR / e["wav"]).stat().st_size for e in entries)
    total_s = sum(e["duration_s"] for e in entries)
    print(f"TOTAL {len(entries)} clips, {total_s:.0f} s audio, {size / 1e6:.1f} MB of WAV")
    for src in ("hinglish_clean",):
        prof = script_profile(" ".join(e["reference"] for e in entries if e["source"] == src))
        print(
            f"Hinglish reference script ({src}): "
            + ", ".join(f"{k}={v:.0%}" for k, v in prof.items())
        )


if __name__ == "__main__":
    main()
