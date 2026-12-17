"""Tests for the pure STT-spike helpers (spikes/stt/common.py)."""

import numpy as np
import pytest

from spikes.stt.common import cer, mix_at_snr, normalize_text, script_profile, wer


def test_normalize_removes_punctuation_and_lowercases() -> None:
    assert normalize_text("Hello,  World! I'm   here.") == "hello world im here"


def test_normalize_keeps_urdu_letters_and_drops_urdu_full_stop() -> None:
    assert normalize_text("ان کے دور میں۔") == "ان کے دور میں"


def test_normalize_keeps_devanagari_with_vowel_marks() -> None:
    text = "मेल अकाऊंट सेटअप, डायलॉग!"
    assert normalize_text(text) == "मेल अकाऊंट सेटअप डायलॉग"


def test_wer_known_pairs() -> None:
    assert wer("the cat sat", "the cat sat") == 0.0
    assert wer("the cat sat", "the dog sat") == pytest.approx(1 / 3)
    assert wer("The cat, sat.", "the cat sat") == 0.0  # punctuation/case ignored
    assert wer("", "") == 0.0
    assert wer("", "x") == 1.0


def test_cer_known_pairs() -> None:
    assert cer("abcd", "abcd") == 0.0
    assert cer("abcd", "abxd") == pytest.approx(0.25)
    assert cer("آپ کیسے", "آپ کیسے") == 0.0


def test_script_profile() -> None:
    assert script_profile("hello world")["latin"] == 1.0
    assert script_profile("ان کے دور میں")["arabic"] == 1.0
    assert script_profile("मेल अकाऊंट")["devanagari"] == 1.0
    mixed = script_profile("abम")  # 2 Latin letters + 1 Devanagari letter
    assert mixed["latin"] == pytest.approx(2 / 3)
    assert mixed["devanagari"] == pytest.approx(1 / 3)
    assert sum(script_profile("no 123 digits ?").values()) == pytest.approx(1.0)
    assert sum(script_profile("123").values()) == 0.0


def _snr_db(clean: np.ndarray, mixed: np.ndarray) -> float:
    noise = mixed - clean
    return 10 * np.log10(np.mean(clean**2) / np.mean(noise**2))


@pytest.mark.parametrize("snr", [20.0, 10.0, 5.0])
def test_mix_at_snr_hits_target(snr: float) -> None:
    rng = np.random.default_rng(0)
    t = np.arange(16000 * 2) / 16000
    clean = 0.05 * np.sin(2 * np.pi * 220 * t)
    noise = rng.normal(0, 0.1, 16000 // 2)  # shorter than clean: must be tiled
    mixed = mix_at_snr(clean, noise, snr, np.random.default_rng(1))
    assert len(mixed) == len(clean)
    assert _snr_db(clean, mixed) == pytest.approx(snr, abs=0.1)


def test_mix_at_snr_prevents_clipping() -> None:
    rng = np.random.default_rng(0)
    clean = 0.9 * np.sin(np.linspace(0, 200, 16000))
    noise = rng.normal(0, 0.5, 16000)
    mixed = mix_at_snr(clean, noise, 0.0, np.random.default_rng(1))
    assert np.max(np.abs(mixed)) <= 0.99 + 1e-9
