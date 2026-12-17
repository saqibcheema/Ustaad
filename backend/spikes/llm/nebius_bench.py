"""Benchmark candidate LLMs on Nebius Token Factory for the live voice tutor.

Measures time to first token, decode speed, answer quality (LLM judge) and cost.

  Plan only (default; sends nothing, needs no key):  uv run python -m spikes.llm.nebius_bench
  Pipeline test (fake streamer, no key/network):
      uv run python -m spikes.llm.nebius_bench --dry-run
  Real, PAID run (needs NEBIUS_API_KEY in backend/.env):
      uv run python -m spikes.llm.nebius_bench --confirm-paid [--phase smoke|fast|deep|judge|all]

Money safety (Nebius credits are paid):
  * a real run needs --confirm-paid; without it only the plan and worst-case cost are printed,
  * every request first reserves its worst-case cost against --max-usd; when the budget would
    be exceeded, that request and all remaining ones are skipped,
  * every successful result is cached in results.jsonl and never re-sent; errors are not cached.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from collections import defaultdict
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

from spikes.llm.common import (
    CRITERIA,
    StreamAccumulator,
    StreamResult,
    anonymize,
    build_judge_messages,
    build_tutor_messages,
    cost_usd,
    is_roman_urdu,
    parse_judge,
    parse_sse_line,
    summarize,
    tokens_per_second,
    worst_case_cost,
)

BACKEND_DIR = Path(__file__).resolve().parents[2]
QUESTIONS_PATH = BACKEND_DIR / "spikes" / "llm" / "questions.jsonl"
OUTPUT_DIR = BACKEND_DIR / "spikes" / "outputs" / "llm"

BASE_URL = "https://api.tokenfactory.nebius.com/v1"

# ---- model config (USD per 1M tokens: input, output; verified from GET /v1/models) ----
FAST_MODELS: dict[str, tuple[float, float]] = {
    "Qwen/Qwen3-30B-A3B-Instruct-2507": (0.10, 0.30),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "zai-org/GLM-5.3-Flash": (0.15, 0.50),
    "deepseek-ai/DeepSeek-V4.1-Flash-1017": (0.30, 1.20),
    "nvidia/Nemotron-3_5-Lightning": (0.06, 0.24),
}
DEEP_MODELS: dict[str, tuple[float, float]] = {
    "deepseek-ai/DeepSeek-V4-Pro-0813": (1.32, 3.96),
    "moonshotai/Kimi-K3": (3.00, 15.00),
    "zai-org/GLM-5.4": (1.40, 4.40),
}
JUDGE_MODEL = "deepseek-ai/DeepSeek-V4-Pro-0813"
PRICES = {**FAST_MODELS, **DEEP_MODELS}
# Extra request-body fields per model, to switch off (or shorten) thinking for a live answer.
# Measured with a probe on 2026-12-17 (report 003): "none" turns thinking off for Nemotron and
# DeepSeek Flash; gpt-oss rejects "none" (HTTP 400), so it gets "low"; GLM-5.3-Flash kept
# thinking with reasoning_effort "none", chat_template_kwargs and thinking.type "disabled", so it
# runs with its default and the benchmark shows what thinking costs in latency.
EXTRA_BODY: dict[str, dict[str, Any]] = {
    "openai/gpt-oss-120b": {"reasoning_effort": "low"},
    "nvidia/Nemotron-3_5-Lightning": {"reasoning_effort": "none"},
    "deepseek-ai/DeepSeek-V4.1-Flash-1017": {"reasoning_effort": "none"},
}

# ---- run settings ----
PHASES = ("smoke", "fast", "deep", "judge")
SMOKE_QUESTION = "d01"
SMOKE_MAX_TOKENS, FAST_MAX_TOKENS, DEEP_MAX_TOKENS, JUDGE_MAX_TOKENS = 200, 800, 4000, 800
TUTOR_TEMPERATURE = 0.3
JUDGE_SEED = "ustaad-judge-v1"
REQUEST_TIMEOUT_S = 120.0
MAX_429_RETRIES = 3
DEFAULT_RETRY_AFTER_S = 5.0
CHARS_PER_PROMPT_TOKEN = 3  # deliberately pessimistic, so the worst-case estimate stays safe
REASONING_STORE_CHARS = 4000


class RateLimited(Exception):  # noqa: N818 - mirrors HTTP 429 semantics
    def __init__(self, retry_after: float) -> None:
        super().__init__(f"HTTP 429 (Retry-After {retry_after:.0f}s)")
        self.retry_after = retry_after


@dataclass
class Job:
    phase: str
    model: str
    question_id: str
    repeat: int
    messages: list[dict[str, str]]
    max_tokens: int
    temperature: float
    price: tuple[float, float]
    extra: dict[str, Any] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)  # judge: label map and labels

    @property
    def key(self) -> str:
        return f"{self.phase}|{self.model}|{self.question_id}|{self.repeat}"

    @property
    def stat_key(self) -> str:
        return f"judge:{self.model}" if self.phase == "judge" else self.model

    @property
    def worst_case(self) -> float:
        return worst_case_cost(est_prompt_tokens(self.messages), self.max_tokens, self.price)


Streamer = Callable[[Job], Awaitable[StreamResult]]


def est_prompt_tokens(messages: list[dict[str, str]]) -> int:
    return sum(len(m["content"]) for m in messages) // CHARS_PER_PROMPT_TOKEN


# ---------- budget ----------


class Budget:
    """Shared spending cap, safe under asyncio concurrency.

    reserve() books a request's worst case before it is sent; settle() replaces the booking by
    the actual cost. Once a reservation is refused, every later one is refused too.
    """

    def __init__(self, max_usd: float, already_spent: float = 0.0) -> None:
        self.max_usd = max_usd
        self.spent = already_spent
        self.reserved = 0.0
        self.exhausted = False
        self._lock = asyncio.Lock()

    async def reserve(self, worst_case: float) -> bool:
        async with self._lock:
            if self.exhausted or self.spent + self.reserved + worst_case > self.max_usd:
                self.exhausted = True
                return False
            self.reserved += worst_case
            return True

    async def settle(self, reserved: float, actual: float) -> None:
        async with self._lock:
            self.reserved -= reserved
            self.spent += actual


@dataclass
class RunStats:
    sent: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    errors: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    skipped_budget: int = 0
    skipped_judge: list[str] = field(default_factory=list)
    spent_usd: float = 0.0


# ---------- job planning ----------


def tutor_job(phase: str, model: str, row: dict[str, Any], repeat: int, max_tokens: int) -> Job:
    return Job(
        phase, model, row["id"], repeat, build_tutor_messages(row), max_tokens,
        TUTOR_TEMPERATURE, PRICES[model], dict(EXTRA_BODY.get(model, {})),
    )  # fmt: skip


def generation_groups(phase: str, rows: list[dict[str, Any]], repeats: int) -> list[list[Job]]:
    """One group per model; a group's jobs run one after another (no self-contention)."""
    if phase == "smoke":
        row = next((r for r in rows if r["id"] == SMOKE_QUESTION), None)
        row = row or next((r for r in rows if r["kind"] == "doubt"), rows[0])
        return [[tutor_job("smoke", m, row, 0, SMOKE_MAX_TOKENS)] for m in PRICES]
    if phase == "fast":
        doubts = [r for r in rows if r["kind"] == "doubt"]
        return [
            [
                tutor_job("fast", m, r, rep, FAST_MAX_TOKENS)
                for rep in range(repeats)
                for r in doubts
            ]
            for m in FAST_MODELS
        ]
    hard = [r for r in rows if r["kind"] != "doubt"]
    return [[tutor_job("deep", m, r, 0, DEEP_MAX_TOKENS) for r in hard] for m in DEEP_MODELS]


def judge_jobs(
    rows: list[dict[str, Any]], cache: dict[str, dict[str, Any]], placeholders: bool = False
) -> tuple[list[Job], list[str]]:
    """One judge request per question, built from cached answers (repeat 0 of each model).

    A question whose answers are not all cached yet is skipped (its id is returned).
    With placeholders=True (used for the plan) missing answers are replaced by worst-case text.
    """
    jobs: list[Job] = []
    skipped: list[str] = []
    for row in rows:
        is_doubt = row["kind"] == "doubt"
        phase, models, cap = ("fast", FAST_MODELS, FAST_MAX_TOKENS) if is_doubt else (
            "deep", DEEP_MODELS, DEEP_MAX_TOKENS
        )  # fmt: skip
        answers: dict[str, str] = {}
        for model in models:
            rec = cache.get(f"{phase}|{model}|{row['id']}|0")
            if rec is not None:
                answers[model] = rec["text"]
            elif placeholders:
                answers[model] = "x" * (cap * CHARS_PER_PROMPT_TOKEN)
        if len(answers) < len(models):
            skipped.append(row["id"])
            continue
        labelled, label_map = anonymize(answers, f"{JUDGE_SEED}|{row['id']}")
        jobs.append(
            Job(
                "judge", JUDGE_MODEL, row["id"], 0, build_judge_messages(row, labelled),
                JUDGE_MAX_TOKENS, 0.0, PRICES[JUDGE_MODEL],
                # Thinking off: with it on, DeepSeek-V4-Pro spent all 800 tokens reasoning and
                # returned no JSON (25 failed judge calls on 2026-12-17, report 003).
                {"response_format": {"type": "json_object"}, "reasoning_effort": "none"},
                {"label_map": label_map, "labels": [lab for lab, _ in labelled]},
            )
        )  # fmt: skip
    return jobs, skipped


def plan_phase_jobs(
    phase: str, rows: list[dict[str, Any]], repeats: int, cache: dict[str, dict[str, Any]]
) -> list[Job]:
    """All jobs of a phase, flattened (judge uses placeholder answers: this is for the plan)."""
    if phase == "judge":
        return judge_jobs(rows, cache, placeholders=True)[0]
    return [j for group in generation_groups(phase, rows, repeats) for j in group]


def plan_text(
    phases: list[str], rows: list[dict[str, Any]], repeats: int, cache: dict[str, dict[str, Any]],
    max_usd: float,
) -> str:  # fmt: skip
    lines = [
        "PLAN (nothing is sent). Worst case = every request uses all allowed output tokens.",
        "",
    ]
    total_n, total_cost = 0, 0.0
    for phase in phases:
        jobs = plan_phase_jobs(phase, rows, repeats, cache)
        todo = [j for j in jobs if j.key not in cache]
        cost = sum(j.worst_case for j in todo)
        total_n, total_cost = total_n + len(todo), total_cost + cost
        lines.append(
            f"  {phase:<6} {len(jobs):>4} requests, {len(todo):>4} not cached, "
            f"worst case ${cost:.4f}"
        )
    lines += [
        f"  total  {total_n:>4} requests to send, worst case ${total_cost:.4f} "
        f"(budget --max-usd ${max_usd:.2f})",
        "",
        "Add --confirm-paid to run for real (uses Nebius credits).",
    ]
    return "\n".join(lines)


# ---------- streaming ----------


async def collect_stream(
    chunks: AsyncIterator[dict[str, Any]], t0: float, est_prompt: int
) -> StreamResult:
    """Fold a chunk stream into a StreamResult; times are measured from t0 (before sending)."""
    acc = StreamAccumulator()
    async for chunk in chunks:
        acc.feed(chunk, time.perf_counter() - t0)
    return acc.finish(time.perf_counter() - t0, est_prompt)


def build_body(job: Job) -> dict[str, Any]:
    return {
        "model": job.model, "messages": job.messages, "max_tokens": job.max_tokens,
        "temperature": job.temperature, "stream": True,
        "stream_options": {"include_usage": True}, **job.extra,
    }  # fmt: skip


class NebiusStreamer:
    """The real streamer: POST /chat/completions with SSE streaming over one shared client."""

    def __init__(self, api_key: str) -> None:
        self.client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=httpx.Timeout(REQUEST_TIMEOUT_S),
        )

    async def aclose(self) -> None:
        await self.client.aclose()

    async def _chunks(self, job: Job) -> AsyncIterator[dict[str, Any]]:
        async with self.client.stream("POST", "/chat/completions", json=build_body(job)) as resp:
            if resp.status_code == 429:
                try:
                    retry = float(resp.headers.get("retry-after", DEFAULT_RETRY_AFTER_S))
                except ValueError:
                    retry = DEFAULT_RETRY_AFTER_S
                raise RateLimited(retry)
            if resp.status_code >= 400:
                detail = (await resp.aread()).decode("utf-8", "replace")[:300]
                raise RuntimeError(f"HTTP {resp.status_code}: {detail}")
            async for line in resp.aiter_lines():
                parsed = parse_sse_line(line)
                if parsed == "DONE":
                    return
                if isinstance(parsed, dict):
                    yield parsed

    async def __call__(self, job: Job) -> StreamResult:
        t0 = time.perf_counter()  # just before sending
        async with asyncio.timeout(REQUEST_TIMEOUT_S):
            return await collect_stream(self._chunks(job), t0, est_prompt_tokens(job.messages))


class FakeStreamer:
    """Dry-run streamer: a few chunks with small sleeps, some reasoning, a usage chunk."""

    def __init__(self, delay_s: float = 0.01) -> None:
        self.delay_s = delay_s
        self.calls = 0

    async def aclose(self) -> None:
        return None

    async def _chunks(self, job: Job) -> AsyncIterator[dict[str, Any]]:
        def delta(**kw: str) -> dict[str, Any]:
            return {"choices": [{"delta": kw, "finish_reason": None}]}

        if len(job.model) % 2 == 0:  # some "models" stream reasoning first
            for piece in ("Let me think. ", "The excerpt says so. "):
                await asyncio.sleep(self.delay_s)
                yield delta(reasoning_content=piece)
        if job.phase == "judge":
            labels = re.findall(r"### Answer ([A-Z])", job.messages[-1]["content"])
            pieces = [json.dumps({lab: {c: 4 for c in CRITERIA} for lab in labels})]
        else:
            pieces = [
                f"Fake answer from {job.model} ",
                f"for {job.question_id}. ",
                "It makes sense.",
            ]
        for piece in pieces:
            await asyncio.sleep(self.delay_s)
            yield delta(content=piece)
        yield {"choices": [{"delta": {}, "finish_reason": "stop"}]}
        completion = max(len("".join(pieces)) // 4, 1)
        usage = {"prompt_tokens": est_prompt_tokens(job.messages), "completion_tokens": completion}
        yield {"choices": [], "usage": usage}

    async def __call__(self, job: Job) -> StreamResult:
        self.calls += 1
        t0 = time.perf_counter()
        return await collect_stream(self._chunks(job), t0, est_prompt_tokens(job.messages))


async def send_with_retries(
    streamer: Streamer, job: Job, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
) -> StreamResult:
    """On HTTP 429 wait Retry-After and retry (3 times). Latency is measured per attempt."""
    for attempt in range(MAX_429_RETRIES + 1):
        try:
            return await streamer(job)
        except RateLimited as exc:
            if attempt == MAX_429_RETRIES:
                raise RuntimeError(f"still rate limited after {MAX_429_RETRIES} retries") from exc
            print(f"  429 for {job.model}; waiting {exc.retry_after:.0f}s (Retry-After)")
            await sleep(exc.retry_after)
    raise AssertionError("unreachable")


# ---------- cache ----------


def load_cache(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return {r["key"]: r for r in map(json.loads, lines)}


def append_cache(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def build_record(job: Job, res: StreamResult, cost: float, dry: bool) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "key": job.key, "phase": job.phase, "model": job.model,
        "question_id": job.question_id, "repeat": job.repeat,
        "text": res.text, "reasoning": res.reasoning[:REASONING_STORE_CHARS],
        "finish_reason": res.finish_reason,
        "first_token_s": res.first_token_s, "first_content_s": res.first_content_s,
        "total_s": round(res.total_s, 4),
        "tokens_per_s": round(
            tokens_per_second(res.completion_tokens, res.total_s, res.first_token_s), 2
        ),
        "prompt_tokens": res.prompt_tokens, "completion_tokens": res.completion_tokens,
        "usage_estimated": res.usage_estimated, "cost_usd": cost, "dry_run": dry,
    }  # fmt: skip
    if job.phase == "judge":
        scores = parse_judge(res.text, job.meta["labels"])  # ValueError -> not cached
        label_map = job.meta["label_map"]
        rec["scores"] = {label_map[lab]: s for lab, s in scores.items()}
        rec["label_map"] = label_map
    return rec


# ---------- running ----------


async def run_group(
    jobs: list[Job], streamer: Streamer, cache: dict[str, dict[str, Any]], cache_path: Path,
    budget: Budget, stats: RunStats, dry: bool, sleep: Callable[[float], Awaitable[None]],
) -> None:  # fmt: skip
    """Run one model's jobs sequentially: reserve budget, send, settle, cache."""
    for job in jobs:
        if job.key in cache:
            continue
        worst = job.worst_case
        if not await budget.reserve(worst):
            if stats.skipped_budget == 0:
                print(f"Budget of ${budget.max_usd:.2f} would be exceeded; skipping the rest.")
            stats.skipped_budget += 1
            continue
        stats.sent[job.stat_key] += 1
        actual = 0.0
        try:
            res = await send_with_retries(streamer, job, sleep)
            actual = cost_usd(res.prompt_tokens, res.completion_tokens, job.price)
            record = build_record(job, res, actual, dry)
        except Exception as exc:  # noqa: BLE001 - one bad request must not kill the run
            # A timeout or broken stream may still be billed but gives no usage, so the budget
            # conservatively keeps the worst case for it instead of counting $0.
            actual = worst
            stats.errors[job.stat_key] += 1
            print(f"  ERROR {job.key}: {type(exc).__name__}: {exc}"[:300])
            continue  # errors are not cached, so a re-run retries them
        finally:
            await budget.settle(worst, actual)
            stats.spent_usd += actual
        append_cache(cache_path, record)
        cache[job.key] = record
        print(f"  {job.key}: {res.total_s:.2f}s, ${actual:.5f}")


async def run_phase(
    phase: str, rows: list[dict[str, Any]], repeats: int, streamer: Streamer,
    cache: dict[str, dict[str, Any]], cache_path: Path, budget: Budget, stats: RunStats,
    dry: bool, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:  # fmt: skip
    print(f"== phase: {phase}")
    if phase == "judge":
        jobs, skipped = judge_jobs(rows, cache)
        if skipped:
            stats.skipped_judge += skipped
            print(f"  judge: skipping {len(skipped)} question(s) without all answers cached.")
        groups = [jobs]
    else:
        groups = generation_groups(phase, rows, repeats)
    # Models run in parallel; each model's own requests run one after another.
    await asyncio.gather(
        *(run_group(g, streamer, cache, cache_path, budget, stats, dry, sleep) for g in groups)
    )


# ---------- summary ----------


def _fmt(value: float | None, spec: str = ".2f") -> str:
    return "n/a" if value is None else format(value, spec)


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    return out + ["| " + " | ".join(r) + " |" for r in rows]


def build_summary(
    rows: list[dict[str, Any]], cache: dict[str, dict[str, Any]], stats: RunStats, dry: bool,
    max_usd: float,
) -> str:  # fmt: skip
    recs = [r for r in cache.values() if r.get("dry_run", False) == dry]
    by_phase = {p: [r for r in recs if r["phase"] == p] for p in PHASES}
    scores: dict[str, list[dict[str, int]]] = defaultdict(list)
    for rec in by_phase["judge"]:
        for model, s in rec["scores"].items():
            scores[model].append(s)
    errors = dict(stats.errors)
    lines = [f"# LLM benchmark (Nebius){' (DRY RUN: fake streamer)' if dry else ''}", ""]
    lines.append(
        "first_token = first content OR reasoning delta; first_content = first spoken-text delta "
        "(what TTS would wait for). Cost is per answer from reported usage."
    )
    lines.append(
        "Judge note: the judge model is also a DEEP candidate, so it may favour its own style."
    )

    def gen_table(title: str, phase: str, models: dict[str, tuple[float, float]]) -> None:
        stat = summarize(by_phase[phase], errors=errors)
        body = []
        for m in models:
            s = stat.get(m)
            if s is None:
                continue
            body.append([
                m, str(s["n"]), _fmt(s["first_token_med"]), _fmt(s["first_token_p90"]),
                _fmt(s["first_content_med"]), _fmt(s["first_content_p90"]),
                _fmt(s["tokens_per_s_med"], ".1f"), _fmt(s["cost_mean"], ".5f"), str(s["errors"]),
            ])  # fmt: skip
        lines.extend(["", f"## {title}", ""])
        lines.extend(
            _table(
                [
                    "model",
                    "n",
                    "TTFT med s",
                    "TTFT p90 s",
                    "first content med s",
                    "first content p90 s",
                    "tok/s med",
                    "USD/answer",
                    "errors",
                ],
                body,
            )  # fmt: skip
        )

    gen_table("Fast models (live answers)", "fast", FAST_MODELS)
    gen_table("Deep models (hard why/how)", "deep", DEEP_MODELS)

    judged = summarize([], scores=scores)
    for title, models in (("Fast models", FAST_MODELS), ("Deep models", DEEP_MODELS)):
        body = []
        for m in models:
            j = judged.get(m)
            if j and j["judge"]:
                body.append(
                    [m, str(j["judged_n"])]
                    + [_fmt(j["judge"][c], ".2f") for c in (*CRITERIA, "overall")]
                )
        lines.extend(["", f"## Judge scores (1-5): {title}", ""])
        lines.extend(_table(["model", "n", *CRITERIA, "overall"], body))

    smoke = {r["model"]: r for r in by_phase["smoke"]}
    if smoke:
        lines.extend(["", "## Smoke test (does the model stream reasoning_content?)", ""])
        lines.extend(
            _table(
                ["model", "reasoning streamed", "finish", "first token s", "first content s"],
                [
                    [
                        m,
                        "yes" if r["reasoning"] else "no",
                        str(r["finish_reason"]),
                        _fmt(r["first_token_s"]),
                        _fmt(r["first_content_s"]),
                    ]
                    for m, r in sorted(smoke.items())
                ],
            )  # fmt: skip
        )

    roman = next((r for r in rows if r["kind"] == "doubt" and is_roman_urdu(r["question"])), None)
    for title, row in (("Sample answers: d01", next((r for r in rows if r["id"] == "d01"), None)),
                       ("Sample answers: a Roman Urdu doubt", roman)):  # fmt: skip
        if row is None:
            continue
        lines.extend(["", f"## {title} ({row['id']})", "", f"Question: {row['question']}"])
        for m in FAST_MODELS:
            rec = cache.get(f"fast|{m}|{row['id']}|0")
            if rec and rec.get("dry_run", False) == dry:
                lines.extend(["", f"**{m}**", "", rec["text"][:800]])

    lines.extend(
        [
            "",
            "## Run totals",
            "",
            f"- Requests sent this run per model: {dict(stats.sent) or 'none'}",
            f"- Errors this run: {errors or 'none'}; skipped by budget: {stats.skipped_budget}; "
            f"judge questions skipped (answers missing): {len(stats.skipped_judge)}",
            f"- USD spent this run: ${stats.spent_usd:.5f} (budget ${max_usd:.2f})",
            f"- Cumulative USD across the cache: ${sum(r['cost_usd'] for r in recs):.5f}",
        ]
    )
    return "\n".join(lines) + "\n"


# ---------- CLI ----------


def write_summary(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


async def execute(
    rows: list[dict[str, Any]], phases: list[str], repeats: int, max_usd: float,
    streamer: Streamer, cache_path: Path, summary_path: Path, dry: bool,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> RunStats:  # fmt: skip
    cache = load_cache(cache_path)
    cumulative_before = sum(r["cost_usd"] for r in cache.values() if r.get("dry_run", False) == dry)
    # The cap is cumulative: money already spent on cached results counts, so re-running the
    # benchmark can never take the total past --max-usd.
    budget = Budget(max_usd, already_spent=cumulative_before)
    stats = RunStats()
    for phase in phases:
        await run_phase(
            phase, rows, repeats, streamer, cache, cache_path, budget, stats, dry, sleep
        )
    summary = build_summary(rows, cache, stats, dry, max_usd)
    write_summary(summary_path, summary)
    print(
        f"\nRequests sent: {dict(stats.sent) or 'none'}\n"
        f"USD spent this run: ${stats.spent_usd:.5f}; cumulative across cache: "
        f"${cumulative_before + stats.spent_usd:.5f}\nSummary: {summary_path}"
    )
    return stats


def load_questions(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--phase", default="all", choices=[*PHASES, "all"])
    ap.add_argument("--repeats", type=int, default=3, help="fast-phase repeats per question")
    ap.add_argument("--max-usd", type=float, default=1.00, help="hard spending cap (default 1.00)")
    ap.add_argument("--confirm-paid", action="store_true", help="required to send real requests")
    ap.add_argument("--dry-run", action="store_true", help="fake streamer; no key, no network")
    args = ap.parse_args(argv)

    if not QUESTIONS_PATH.exists():
        print(f"Questions file not found: {QUESTIONS_PATH}")
        return 1
    rows = load_questions(QUESTIONS_PATH)
    phases = list(PHASES) if args.phase == "all" else [args.phase]
    suffix = "_dryrun" if args.dry_run else ""
    cache_path = OUTPUT_DIR / f"results{suffix}.jsonl"
    summary_path = OUTPUT_DIR / f"summary{suffix}.md"

    streamer: FakeStreamer | NebiusStreamer
    if args.dry_run:
        streamer = FakeStreamer()
    else:
        if not args.confirm_paid:
            print(plan_text(phases, rows, args.repeats, load_cache(cache_path), args.max_usd))
            return 0
        load_dotenv(BACKEND_DIR / ".env")
        api_key = os.environ.get("NEBIUS_API_KEY", "").strip()
        if not api_key:
            print("NEBIUS_API_KEY is missing in backend/.env.")
            return 1
        streamer = NebiusStreamer(api_key)

    async def go() -> None:
        try:
            await execute(rows, phases, args.repeats, args.max_usd, streamer, cache_path,
                          summary_path, args.dry_run)  # fmt: skip
        finally:
            await streamer.aclose()

    asyncio.run(go())
    return 0


if __name__ == "__main__":
    sys.exit(main())
