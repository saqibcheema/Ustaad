"""Offline tests for the TTS ear-test spike (no network, no Kokoro model)."""

from __future__ import annotations

import base64
import io
import json
import wave
from pathlib import Path

import pytest

from spikes.tts import make_listen_page as listen
from spikes.tts import make_sentences as ms
from spikes.tts import tts_bench as tb
from spikes.tts.common import (
    collect_pcm_stream,
    fake_tone_pcm,
    first_sentences,
    parse_sarvam_response,
    pcm_duration_s,
    rtf,
    summarize,
    summary_markdown,
    wav_bytes_to_pcm,
    wav_duration_s,
    write_wav,
)


def wav_bytes(seconds: float = 0.5, rate: int = 24000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))
    return buf.getvalue()


# ---------- audio math ----------


def test_write_wav_and_duration(tmp_path: Path) -> None:
    pcm = fake_tone_pcm(1.5, 22050)
    path = tmp_path / "a" / "x.wav"
    write_wav(path, pcm, 22050)
    assert wav_duration_s(path) == pytest.approx(1.5, abs=1e-3)
    assert pcm_duration_s(len(pcm), 22050) == pytest.approx(1.5, abs=1e-3)


def test_rtf() -> None:
    assert rtf(1.0, 4.0) == 0.25
    assert rtf(1.0, 0.0) == float("inf")


def test_first_sentences_keeps_two() -> None:
    text = "**Pehla** sentence hai. Doosra yahan hai!\nTeesra nahi chahiye. Chautha bhi nahi."
    assert first_sentences(text, 2) == "Pehla sentence hai. Doosra yahan hai!"
    assert first_sentences("Sirf ek.", 2) == "Sirf ek."


# ---------- response parsing ----------


def test_parse_sarvam_response_roundtrip() -> None:
    audio = wav_bytes(0.5)
    payload = {"request_id": "r", "audios": [base64.b64encode(audio).decode()]}
    assert parse_sarvam_response(payload) == audio
    pcm, rate = wav_bytes_to_pcm(parse_sarvam_response(payload))
    assert rate == 24000 and pcm_duration_s(len(pcm), rate) == pytest.approx(0.5)


@pytest.mark.parametrize("bad", [None, {}, {"audios": []}, {"audios": [1]}, {"audios": ["!!"]}])
def test_parse_sarvam_response_rejects_bad_payloads(bad: object) -> None:
    with pytest.raises(ValueError):
        parse_sarvam_response(bad)


def test_wav_bytes_to_pcm_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        wav_bytes_to_pcm(b"not a wav")


def test_collect_pcm_stream_times_first_chunk_and_trims_odd_byte() -> None:
    times = iter([0.4, 1.0])  # first chunk seen at 0.4, end at 1.0
    result = collect_pcm_stream([b"", b"\x01\x00\x02", b"\x00\x03"], lambda: next(times))
    assert result.first_audio_s == 0.4 and result.total_s == 1.0
    assert result.pcm == b"\x01\x00\x02\x00"  # 5 bytes joined, dangling byte dropped


def test_eleven_clip_requires_audio() -> None:
    streamed = collect_pcm_stream([], lambda: 0.1)
    with pytest.raises(RuntimeError):
        tb.eleven_clip(streamed)


def test_sarvam_clip_uses_total_as_first_audio() -> None:
    payload = {"audios": [base64.b64encode(wav_bytes()).decode()]}
    clip = tb.sarvam_clip(payload, 0.7)
    assert clip.first_audio_s == clip.total_s == 0.7 and clip.sample_rate == 24000


# ---------- sentences ----------


def llm_row(qid: str, text: str, model: str = ms.MODEL, repeat: int = 0) -> dict:
    return {"phase": "fast", "model": model, "question_id": qid, "repeat": repeat, "text": text}


def test_pick_rows_prefers_roman_urdu_questions_and_first_ten() -> None:
    results = [llm_row(q, f"Answer {q}. Second sentence. Third.") for q in ms.PREFERRED_QUESTIONS]
    results += [llm_row("d01", "Not preferred."), llm_row("d02", "Other repeat.", repeat=1)]
    results += [llm_row("d03", "Other model.", model="x")]
    rows = ms.pick_rows(results)
    assert [r["source_question_id"] for r in rows] == ms.PREFERRED_QUESTIONS[:10]
    assert rows[0]["id"] == "s01" and rows[0]["roman"] == "Answer d02. Second sentence."


def test_build_sentences_cache_sends_zero_requests() -> None:
    rows = [{"id": "s01", "source_question_id": "d02", "roman": "Hello there."}]
    calls: list[str] = []

    def rewrite(text: str) -> str:
        calls.append(text)
        return "DEV " + text

    final, cache, sent = ms.build_sentences(rows, {}, rewrite)
    assert sent == 1 and final[0]["devanagari"] == "DEV Hello there."
    _, _, sent2 = ms.build_sentences(rows, cache, rewrite)
    assert sent2 == 0 and len(calls) == 1


def test_clean_rewrite_strips_fences_and_quotes() -> None:
    assert ms.clean_rewrite('```\n"नमस्ते CAC"\n```') == "नमस्ते CAC"


def test_plan_text_mentions_worst_case_and_gate() -> None:
    rows = [{"id": "s01", "roman": "Hi there."}]
    text = ms.plan_text(rows, {})
    assert "1 requests, worst case $" in text and "--confirm-paid" in text


def test_main_without_confirm_sends_nothing_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    results = tmp_path / "results.jsonl"
    results.write_text(
        "".join(json.dumps(llm_row(q, f"Answer {q}. Two.")) + "\n" for q in ms.PREFERRED_QUESTIONS),
        "utf-8",
    )
    monkeypatch.setattr(ms, "LLM_RESULTS_PATH", results)
    monkeypatch.setattr(ms, "REWRITE_CACHE_PATH", tmp_path / "rewrites.jsonl")
    monkeypatch.setattr(ms, "SENTENCES_PATH", tmp_path / "sentences.jsonl")

    def boom(_key: str) -> None:
        raise AssertionError("network must not be used")

    monkeypatch.setattr(ms, "nebius_rewriter", boom)
    assert ms.main([]) == 0
    assert not (tmp_path / "sentences.jsonl").exists()


# ---------- gating ----------

KEYED = next(c for c in tb.CANDIDATES if c.provider == "sarvam")
KOKORO = next(c for c in tb.CANDIDATES if c.provider == "kokoro")


def test_decide_mode_gating() -> None:
    key = {"SARVAM_API_KEY": "x"}
    assert tb.decide_mode(KOKORO, {}, False, False)[0] == "real"
    assert tb.decide_mode(KEYED, {}, True, False)[0] == "skip"  # no key
    assert tb.decide_mode(KEYED, key, False, False) == ("skip", "not sent: needs --confirm-paid")
    assert tb.decide_mode(KEYED, key, True, False)[0] == "real"
    assert tb.decide_mode(KEYED, {}, False, True)[0] == "fake"  # dry run needs no key


def test_plan_text_reports_characters() -> None:
    rows = [{"id": "s01", "roman": "abc", "devanagari": "abcdef"}]
    text = tb.plan_text(tb.select(["sarvam"]), rows, set(), {"SARVAM_API_KEY": "x"}, True, False)
    assert "total sarvam: 12 characters" in text  # 2 candidates x 6 chars


# ---------- run loop ----------


def test_run_candidate_skips_cache_saves_clip_and_isolates_errors(tmp_path: Path) -> None:
    rows = [
        {"id": "s01", "roman": "a" * 10, "devanagari": "b" * 10},
        {"id": "s02", "roman": "c" * 10, "devanagari": "d" * 10},
    ]
    sent: list[str] = []

    def synth(_cand: tb.Candidate, text: str) -> tb.Clip:
        sent.append(text)
        if text.startswith("d"):
            raise RuntimeError("boom")
        return tb.Clip(fake_tone_pcm(1.0, 22050), 22050, 0.2, 0.5)

    records: list[dict] = []
    cache: set[str] = set()
    errors = tb.run_candidate(KEYED, rows, synth, 1, cache, tmp_path, "real", records.append)
    assert errors == 1 and len(records) == 1
    assert records[0]["rtf"] == pytest.approx(0.5) and records[0]["characters"] == 10
    assert (tmp_path / "clips" / KEYED.name / "s01.wav").exists()

    sent.clear()  # re-run: the cached sentence is not sent again, the failed one is retried
    tb.run_candidate(KEYED, rows, synth, 1, cache, tmp_path, "real", records.append)
    assert sent == ["d" * 10]


def test_summarize_counts_characters_once_and_errors() -> None:
    recs = [
        {"candidate": "k", "repeat": r, "characters": 100, "first_audio_s": t, "rtf": t / 2}
        for r, t in [(0, 1.0), (1, 3.0)]
    ]
    stats = summarize(recs, {"k": 1, "z": 2})
    assert stats["k"]["n"] == 2 and stats["k"]["characters"] == 100
    assert stats["k"]["first_audio_med"] == 2.0 and stats["k"]["errors"] == 1
    assert stats["z"]["n"] == 0
    assert "| k | 2 |" in summary_markdown(stats)


# ---------- listen page ----------


def make_clips(root: Path, cands: list[str], ids: list[str]) -> None:
    for c in cands:
        for i in ids:
            write_wav(root / c / f"{i}.wav", fake_tone_pcm(0.1, 22050), 22050)


def test_listen_page_has_every_clip_once_and_shuffles_deterministically(tmp_path: Path) -> None:
    cands = ["c1", "c2", "c3", "c4", "c5"]
    ids = [f"s{i:02d}" for i in range(1, 6)]
    make_clips(tmp_path, cands, ids)
    rows = [{"id": i, "roman": f"text {i}"} for i in ids]
    data = listen.build_page_data(rows, tmp_path)
    assert data == listen.build_page_data(rows, tmp_path)  # deterministic
    orders = {tuple(c["candidate"] for c in s["clips"]) for s in data}
    assert len(orders) > 1  # different order per sentence
    for s in data:
        assert [c["label"] for c in s["clips"]] == list("ABCDE")
    html = listen.render_page(data)
    for c in cands:
        for i in ids:
            assert html.count(f"clips/{c}/{i}.wav") == 1
    assert "localStorage" in html and "Reveal" in html and "Copy results JSON" in html


def test_listen_page_skips_missing_clips(tmp_path: Path) -> None:
    make_clips(tmp_path, ["c1"], ["s01"])
    make_clips(tmp_path, ["c2"], ["s02"])
    data = listen.build_page_data(
        [{"id": "s01", "roman": "a"}, {"id": "s02", "roman": "b"}], tmp_path
    )
    assert [len(s["clips"]) for s in data] == [1, 1]
