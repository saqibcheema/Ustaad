"""Tests for the benchmark plumbing (no network): job planning, caching, budget."""

from pathlib import Path

from spikes.stt.groq_bench import (
    LARGE,
    TURBO,
    load_cache,
    make_fake_transcriber,
    plan_jobs,
    run_jobs,
)


def _clip(i: int, lang: str) -> dict:
    return {
        "id": f"c{i}", "language": lang, "condition": "clean", "snr_db": None,
        "reference": "one two three four five", "duration_s": 3.0, "wav": f"wav/c{i}.wav",
    }  # fmt: skip


def test_plan_counts_and_prompt_only_for_non_english() -> None:
    clips = [_clip(0, "en"), _clip(1, "ur"), _clip(2, "hinglish")]
    jobs = plan_jobs(clips)
    assert sum(j.model == TURBO and j.variant == "auto" for j in jobs) == 3
    assert sum(j.model == TURBO and j.variant == "prompt" for j in jobs) == 2
    assert sum(j.model == LARGE for j in jobs) == 3


def test_cache_prevents_resending_and_budget_is_per_model(tmp_path: Path) -> None:
    clips = [_clip(i, "ur") for i in range(4)]
    cache = tmp_path / "r.jsonl"
    fake = make_fake_transcriber()
    stats = run_jobs(plan_jobs(clips), fake, cache, max_requests=5, dry_run=True)
    assert stats["sent"][TURBO] == 5 and stats["sent"][LARGE] == 4
    first = len(load_cache(cache))
    stats2 = run_jobs(plan_jobs(clips), fake, cache, max_requests=5, dry_run=True)
    assert stats2["sent"].get(LARGE, 0) == 0  # all LARGE jobs already cached
    assert stats2["sent"][TURBO] == 3  # remaining 3 of 8 turbo jobs
    assert len(load_cache(cache)) == first + 3


# ---------- Cloudflare provider ----------


def test_cloudflare_jobs_planned_and_keys_do_not_collide() -> None:
    from spikes.stt.groq_bench import CF_TURBO

    clips = [_clip(0, "en"), _clip(1, "ur"), _clip(2, "hinglish")]
    jobs = plan_jobs(clips, ("groq", "cloudflare"))
    cf = [j for j in jobs if j.provider == "cloudflare"]
    assert sum(j.variant == "auto" for j in cf) == 3
    assert sum(j.variant == "prompt" for j in cf) == 2
    assert all(j.model == CF_TURBO for j in cf)
    assert len({j.key for j in jobs}) == len(jobs)
    assert plan_jobs(clips) == [j for j in jobs if j.provider == "groq"]


def test_groq_key_format_unchanged_and_old_cache_line_recognised(tmp_path: Path) -> None:
    import json

    clips = [_clip(0, "en")]
    old = {"key": f"c0|{TURBO}|auto", "clip_id": "c0", "model": TURBO, "variant": "auto",
           "text": "x", "latency_s": 1.0, "audio_s": 3.0,
           "script": {"latin": 1.0, "arabic": 0.0, "devanagari": 0.0}, "dry_run": True}  # fmt: skip
    cache = tmp_path / "r.jsonl"
    cache.write_text(json.dumps(old) + "\n", encoding="utf-8")
    groq_job = next(j for j in plan_jobs(clips) if j.model == TURBO and j.variant == "auto")
    assert groq_job.key in load_cache(cache)
    stats = run_jobs(plan_jobs(clips, ("groq", "cloudflare")), make_fake_transcriber(),
                     cache, 60, True)  # fmt: skip
    assert stats["sent"].get(TURBO, 0) == 0  # cached Groq line recognised, not resent
    assert stats["sent"].get("@cf/openai/whisper-large-v3-turbo") == 1


def test_cloudflare_body_has_base64_audio_and_prompt_only_for_prompt_variant() -> None:
    import base64

    from spikes.stt.groq_bench import STYLE_PROMPT, build_cloudflare_body

    auto = build_cloudflare_body(b"\x00\x01abc", "auto")
    assert base64.b64decode(auto["audio"]) == b"\x00\x01abc"
    assert "initial_prompt" not in auto and "language" not in auto
    assert build_cloudflare_body(b"x", "prompt")["initial_prompt"] == STYLE_PROMPT


def test_cloudflare_response_parsing() -> None:
    import pytest

    from spikes.stt.groq_bench import CloudflareRateLimit, parse_cloudflare_response

    ok = {"success": True, "errors": [], "result": {"text": " hello world "}}
    assert parse_cloudflare_response(200, ok) == "hello world"
    err = {"success": False, "errors": [{"code": 10000, "message": "bad token"}], "result": None}
    with pytest.raises(RuntimeError, match="10000: bad token"):
        parse_cloudflare_response(403, err)
    with pytest.raises(RuntimeError, match="no result.text"):
        parse_cloudflare_response(200, {"success": True, "result": {}})
    with pytest.raises(CloudflareRateLimit) as exc:
        parse_cloudflare_response(429, err, {"retry-after": "7"})
    assert exc.value.retry_after == 7.0


def test_missing_cloudflare_env_skips_provider_without_traceback(capsys) -> None:
    from spikes.stt.groq_bench import build_transcribers

    out, used = build_transcribers(("cloudflare",), False, env={"CLOUDFLARE_API_TOKEN": "t"})
    assert out == {} and used == ()
    assert "Skipping cloudflare" in capsys.readouterr().out
