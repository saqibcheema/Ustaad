"""Tests for the LLM benchmark spike (no network): cost math, parsing, budget, dry run."""

import asyncio
import json
from pathlib import Path

import pytest

from spikes.llm import nebius_bench as nb
from spikes.llm.common import (
    CRITERIA,
    StreamAccumulator,
    anonymize,
    build_judge_messages,
    build_tutor_messages,
    cost_usd,
    parse_judge,
    parse_sse_line,
    summarize,
    tokens_per_second,
    worst_case_cost,
)


def _rows() -> list[dict]:
    base = {"domain": "marketing", "must_cover": ["CAC"], "must_avoid": ["wrong"]}
    return [
        {**base, "id": "d01", "kind": "doubt", "excerpt": "CAC is cost.",
         "question": "What is CAC?"},
        {**base, "id": "d02", "kind": "doubt", "excerpt": "LTV is value.",
         "question": "mujhe yeh LTV samajh nahi aaya, kya hai ye?"},
        {**base, "id": "h01", "kind": "hard", "excerpt": "Funnels.", "question": "Why funnels?"},
    ]  # fmt: skip


# ---------- pure helpers ----------


def test_cost_math_and_worst_case() -> None:
    assert cost_usd(1_000_000, 0, (0.10, 0.30)) == pytest.approx(0.10)
    assert cost_usd(2000, 500, (1.0, 4.0)) == pytest.approx(0.002 + 0.002)
    assert worst_case_cost(1000, 800, (0.15, 0.60)) == pytest.approx(
        cost_usd(1000, 800, (0.15, 0.6))
    )
    assert worst_case_cost(0, 4000, (3.0, 15.0)) == pytest.approx(0.06)


def test_tokens_per_second_guards_against_zero_time() -> None:
    assert tokens_per_second(100, 2.0, 1.0) == pytest.approx(100.0)
    assert tokens_per_second(100, 1.0, 1.0) == pytest.approx(100 / 1e-3)
    assert tokens_per_second(100, 1.0, None) == 0.0


def test_parse_sse_line() -> None:
    assert parse_sse_line('data: {"a": 1}') == {"a": 1}
    assert parse_sse_line("data: [DONE]") == "DONE"
    assert parse_sse_line("") is None
    assert parse_sse_line(": keep-alive") is None
    assert parse_sse_line("data: {broken") is None
    assert parse_sse_line("event: ping") is None
    assert parse_sse_line("data: [1, 2]") is None


def test_stream_accumulator_times_and_usage() -> None:
    acc = StreamAccumulator()
    acc.feed({"choices": [{"delta": {"role": "assistant", "content": ""}}]}, 0.1)
    acc.feed({"choices": [{"delta": {"reasoning_content": "hmm"}}]}, 0.2)
    acc.feed({"choices": [{"delta": {"content": "Hi"}}]}, 0.5)
    acc.feed({"choices": [{"delta": {"content": " there"}, "finish_reason": "stop"}]}, 0.6)
    acc.feed({"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 7}}, 0.7)
    res = acc.finish(0.7, est_prompt_tokens=99)
    assert (res.text, res.reasoning, res.finish_reason) == ("Hi there", "hmm", "stop")
    assert res.first_token_s == 0.2 and res.first_content_s == 0.5
    assert (res.prompt_tokens, res.completion_tokens, res.usage_estimated) == (10, 7, False)


def test_stream_accumulator_estimates_when_usage_missing_and_raises_on_error() -> None:
    acc = StreamAccumulator()
    acc.feed({"choices": [{"delta": {"content": "x" * 40}}]}, 0.1)
    res = acc.finish(0.3, est_prompt_tokens=50)
    assert (res.prompt_tokens, res.completion_tokens, res.usage_estimated) == (50, 10, True)
    with pytest.raises(RuntimeError, match="stream error"):
        acc.feed({"error": {"message": "boom"}}, 0.4)


def test_prompts_contain_the_right_parts() -> None:
    row = _rows()[0]
    msgs = build_tutor_messages(row)
    assert msgs[0]["role"] == "system" and "Ustaad" in msgs[0]["content"]
    assert row["excerpt"] in msgs[1]["content"] and row["question"] in msgs[1]["content"]
    judge = build_judge_messages(row, [("A", "first"), ("B", "second")])[1]["content"]
    assert "### Answer A\nfirst" in judge and "### Answer B\nsecond" in judge
    assert "CAC" in judge and "wrong" in judge


def _scores(n: int = 4) -> dict:
    return {c: n for c in CRITERIA}


def test_parse_judge_accepts_fences_and_surrounding_text() -> None:
    body = json.dumps({"A": _scores(5), "B": _scores(2)})
    for text in (body, f"```json\n{body}\n```", f"Here you go:\n{body}\nDone."):
        out = parse_judge(text, ["A", "B"])
        assert out["A"]["correctness"] == 5 and out["B"]["spoken_style"] == 2


@pytest.mark.parametrize(
    "bad",
    [
        "not json",
        "[1, 2]",
        json.dumps({"A": _scores()}),  # label B missing
        json.dumps({"A": _scores(), "B": {"correctness": 3}}),  # criteria missing
        json.dumps({"A": _scores(), "B": _scores(6)}),  # out of range
        json.dumps({"A": _scores(), "B": {**_scores(), "correctness": "high"}}),
        json.dumps({"A": _scores(), "B": {**_scores(), "correctness": 3.5}}),
    ],
)
def test_parse_judge_rejects_bad_shapes(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_judge(bad, ["A", "B"])


def test_anonymize_is_deterministic_and_maps_back() -> None:
    answers = {"m1": "one", "m2": "two", "m3": "three"}
    a1, map1 = anonymize(answers, "seed")
    a2, map2 = anonymize(dict(reversed(list(answers.items()))), "seed")
    assert a1 == a2 and map1 == map2
    assert [lab for lab, _ in a1] == ["A", "B", "C"]
    assert {map1[lab]: text for lab, text in a1} == answers
    orders = {tuple(anonymize(answers, s)[1].values()) for s in range(20)}
    assert len(orders) > 1  # different seeds do shuffle


def test_summarize_medians_p90_and_judge_means() -> None:
    recs = [
        {"model": "m", "first_token_s": 0.1 * i, "first_content_s": 0.2 * i,
         "tokens_per_s": 50.0, "cost_usd": 0.01}
        for i in range(1, 6)
    ]  # fmt: skip
    scores = {"m": [_scores(4), _scores(2)]}
    out = summarize(recs, scores, {"m": 1, "other": 2})
    s = out["m"]
    assert s["n"] == 5 and s["first_token_med"] == pytest.approx(0.3)
    assert s["first_token_p90"] == pytest.approx(0.46) and s["first_content_med"] == pytest.approx(
        0.6
    )
    assert s["tokens_per_s_med"] == 50.0 and s["cost_mean"] == pytest.approx(0.01)
    assert s["judge"]["correctness"] == 3.0 and s["judge"]["overall"] == 3.0 and s["errors"] == 1
    assert out["other"]["n"] == 0 and out["other"]["errors"] == 2


# ---------- budget ----------


def test_budget_concurrent_reservations_never_exceed_cap() -> None:
    async def scenario() -> tuple[int, int, float]:
        budget = nb.Budget(1.0)
        peak = 0.0

        async def worker() -> bool:
            nonlocal peak
            ok = await budget.reserve(0.15)
            peak = max(peak, budget.spent + budget.reserved)
            await asyncio.sleep(0.01)
            if ok:
                await budget.settle(0.15, 0.10)
            return ok

        results = await asyncio.gather(*(worker() for _ in range(20)))
        return sum(results), len(results) - sum(results), peak

    granted, refused, peak = asyncio.run(scenario())
    assert granted == 6 and refused == 14  # 6 * 0.15 = 0.90 fits, the 7th would be 1.05
    assert peak <= 1.0 + 1e-9


def test_budget_refuses_everything_after_first_refusal() -> None:
    async def scenario() -> list[bool]:
        budget = nb.Budget(0.10)
        return [await budget.reserve(0.08), await budget.reserve(0.08), await budget.reserve(0.001)]

    assert asyncio.run(scenario()) == [True, False, False]


def test_run_stops_when_budget_is_too_small(tmp_path: Path) -> None:
    streamer = nb.FakeStreamer(delay_s=0)
    rows = _rows()
    stats = asyncio.run(
        nb.execute(
            rows, ["fast"], 1, 0.0001, streamer, tmp_path / "r.jsonl", tmp_path / "s.md", True
        )
    )
    assert streamer.calls == 0 and stats.skipped_budget > 0


def test_failed_request_is_charged_its_worst_case(tmp_path: Path) -> None:
    class Broken:
        async def __call__(self, job: nb.Job):
            raise TimeoutError("stream died")

    worst = sum(
        nb.tutor_job("fast", m, _rows()[0], 0, nb.FAST_MAX_TOKENS).worst_case
        for m in nb.FAST_MODELS
    )
    stats = asyncio.run(
        nb.execute(_rows()[:1], ["fast"], 1, 1.0, Broken(), tmp_path / "r.jsonl",
                   tmp_path / "s.md", True)
    )  # fmt: skip
    assert stats.errors and stats.spent_usd == pytest.approx(worst)


def test_budget_cap_includes_money_already_spent_in_cache(tmp_path: Path) -> None:
    cache = tmp_path / "r.jsonl"
    asyncio.run(
        nb.execute(_rows()[:1], ["fast"], 1, 1.0, nb.FakeStreamer(0), cache, tmp_path / "s.md",
                   True)
    )  # fmt: skip
    # Pretend the earlier run cost almost the whole budget.
    recs = [json.loads(ln) for ln in cache.read_text(encoding="utf-8").splitlines()]
    recs[0]["cost_usd"] = 0.99999
    cache.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
    streamer = nb.FakeStreamer(delay_s=0)
    stats = asyncio.run(
        nb.execute(_rows(), ["fast"], 1, 1.0, streamer, cache, tmp_path / "s.md", True)
    )
    assert streamer.calls == 0 and stats.skipped_budget > 0


# ---------- retries ----------


def test_429_is_retried_with_retry_after_then_succeeds() -> None:
    waits: list[float] = []

    async def fake_sleep(s: float) -> None:
        waits.append(s)

    class Flaky:
        n = 0

        async def __call__(self, job: nb.Job):
            self.n += 1
            if self.n <= 2:
                raise nb.RateLimited(7.0)
            return await nb.FakeStreamer(0)(job)

    job = nb.tutor_job("fast", "openai/gpt-oss-120b", _rows()[0], 0, 800)
    res = asyncio.run(nb.send_with_retries(Flaky(), job, fake_sleep))
    assert res.text and waits == [7.0, 7.0]


def test_429_gives_up_after_three_retries() -> None:
    async def always(job: nb.Job):
        raise nb.RateLimited(1.0)

    async def no_sleep(s: float) -> None:
        return None

    job = nb.tutor_job("fast", "openai/gpt-oss-120b", _rows()[0], 0, 800)
    with pytest.raises(RuntimeError, match="rate limited"):
        asyncio.run(nb.send_with_retries(always, job, no_sleep))


def test_request_body_has_streaming_usage_and_model_extras() -> None:
    gpt = nb.build_body(nb.tutor_job("fast", "openai/gpt-oss-120b", _rows()[0], 0, 800))
    assert gpt["stream"] is True and gpt["stream_options"] == {"include_usage": True}
    assert gpt["reasoning_effort"] == "low" and gpt["max_tokens"] == 800
    other = nb.build_body(nb.tutor_job("fast", "zai-org/GLM-5.3-Flash", _rows()[0], 0, 800))
    assert "reasoning_effort" not in other


# ---------- dry run end to end ----------


def test_dry_run_end_to_end_and_cache(tmp_path: Path) -> None:
    rows = _rows()
    cache, summary = tmp_path / "results_dryrun.jsonl", tmp_path / "summary_dryrun.md"
    streamer = nb.FakeStreamer(delay_s=0.001)
    stats = asyncio.run(nb.execute(rows, list(nb.PHASES), 2, 1.0, streamer, cache, summary, True))
    n_models = len(nb.PRICES)
    expected = n_models + 2 * 2 * len(nb.FAST_MODELS) + 1 * len(nb.DEEP_MODELS) + 3
    assert streamer.calls == expected == sum(stats.sent.values())
    assert not stats.errors and stats.skipped_budget == 0 and not stats.skipped_judge
    records = nb.load_cache(cache)
    assert len(records) == expected
    judge = records["judge|" + nb.JUDGE_MODEL + "|d01|0"]
    assert set(judge["scores"]) == set(nb.FAST_MODELS)
    assert all(rec["dry_run"] for rec in records.values())
    text = summary.read_text(encoding="utf-8")
    assert "DRY RUN" in text and "Fast models (live answers)" in text
    assert "Sample answers: a Roman Urdu doubt (d02)" in text and "Smoke test" in text

    # Second run: everything is cached, so nothing is sent again.
    again = nb.FakeStreamer(delay_s=0)
    stats2 = asyncio.run(nb.execute(rows, list(nb.PHASES), 2, 1.0, again, cache, summary, True))
    assert again.calls == 0 and not stats2.sent and len(nb.load_cache(cache)) == expected


def test_judge_skips_questions_whose_answers_are_not_cached(tmp_path: Path) -> None:
    streamer = nb.FakeStreamer(delay_s=0)
    stats = asyncio.run(
        nb.execute(
            _rows(), ["judge"], 1, 1.0, streamer, tmp_path / "r.jsonl", tmp_path / "s.md", True
        )
    )
    assert streamer.calls == 0 and sorted(stats.skipped_judge) == ["d01", "d02", "h01"]


def test_bad_judge_reply_is_error_not_cached(tmp_path: Path) -> None:
    cache = tmp_path / "r.jsonl"
    asyncio.run(nb.execute(_rows(), ["fast", "deep"], 1, 1.0, nb.FakeStreamer(0), cache,
                           tmp_path / "s.md", True))  # fmt: skip

    class BadJudge(nb.FakeStreamer):
        async def __call__(self, job: nb.Job):
            res = await super().__call__(job)
            if job.phase == "judge":
                res.text = "oops"
            return res

    stats = asyncio.run(
        nb.execute(_rows(), ["judge"], 1, 1.0, BadJudge(0), cache, tmp_path / "s.md", True)
    )
    assert sum(stats.errors.values()) == 3
    assert not any(k.startswith("judge|") for k in nb.load_cache(cache))


# ---------- CLI safety ----------


def _patch_paths(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    q = tmp_path / "questions.jsonl"
    q.write_text("\n".join(json.dumps(r) for r in _rows()) + "\n", encoding="utf-8")
    monkeypatch.setattr(nb, "QUESTIONS_PATH", q)
    monkeypatch.setattr(nb, "OUTPUT_DIR", tmp_path / "out")


def test_without_confirm_paid_prints_plan_and_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _patch_paths(monkeypatch, tmp_path)
    monkeypatch.delenv("NEBIUS_API_KEY", raising=False)

    def boom(*a, **k):
        raise AssertionError("a real streamer must not be created without --confirm-paid")

    monkeypatch.setattr(nb, "NebiusStreamer", boom)
    monkeypatch.setattr(nb, "load_dotenv", boom)
    assert nb.main([]) == 0
    out = capsys.readouterr().out
    assert "PLAN" in out and "worst case $" in out and "--confirm-paid" in out
    assert not (tmp_path / "out").exists()


def test_confirm_paid_without_key_exits_1(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _patch_paths(monkeypatch, tmp_path)
    monkeypatch.setattr(nb, "load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("NEBIUS_API_KEY", raising=False)
    assert nb.main(["--confirm-paid"]) == 1
    assert "NEBIUS_API_KEY" in capsys.readouterr().out


def test_missing_questions_file_exits_1(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(nb, "QUESTIONS_PATH", tmp_path / "nope.jsonl")
    assert nb.main([]) == 1
    assert "not found" in capsys.readouterr().out


def test_cli_dry_run_writes_dryrun_files(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _patch_paths(monkeypatch, tmp_path)
    # Use the real class but without sleeps to keep the test fast.
    real = nb.FakeStreamer

    def fast_fake():
        s = real.__new__(real)
        s.delay_s, s.calls = 0, 0
        return s

    monkeypatch.setattr(nb, "FakeStreamer", fast_fake)
    assert nb.main(["--dry-run", "--repeats", "1"]) == 0
    assert (tmp_path / "out" / "results_dryrun.jsonl").exists()
    assert (tmp_path / "out" / "summary_dryrun.md").exists()
    assert not (tmp_path / "out" / "results.jsonl").exists()
