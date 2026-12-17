"""Pure helpers for the LLM spike (no network, no files).

Kept separate from the CLI so they can be unit-tested: a wrong price formula would
silently overspend paid credits, and a wrong SSE or judge parser would silently
corrupt every latency and quality number in the benchmark.
"""

from __future__ import annotations

import json
import random
import re
import statistics
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import numpy as np

# WHY these rules: the answer is spoken by TTS in a phone-call style, so markdown, lists and
# long monologues are quality defects, and the Roman Urdu touch is a product requirement.
TUTOR_SYSTEM_PROMPT = (
    "You are Ustaad, a friendly voice tutor. The user was listening to a book and interrupted "
    "with a doubt. Answer from the book excerpt first; if the excerpt does not cover it, say so "
    "briefly and then explain from general knowledge. Speak naturally as in a phone call: 2 to 5 "
    "short sentences, about 60 to 110 words, no markdown, no lists, no headings. Keep English "
    "technical terms. If the user mixes Roman Urdu and English, reply in the same mix with a "
    "light Roman Urdu touch written in Latin letters; otherwise reply in plain English. End by "
    "checking understanding only if it feels natural."
)

CRITERIA = (
    "correctness",
    "grounded_in_excerpt",
    "covers_must_cover",
    "spoken_style",
    "language_fit",
)

JUDGE_SYSTEM_PROMPT = (
    "You are a strict, impartial grader of answers from a voice tutor. Several anonymous answers "
    "to the same question are given. Score EACH answer from 1 (very poor) to 5 (excellent) on:\n"
    "- correctness: facts are right and nothing in must_avoid is claimed.\n"
    "- grounded_in_excerpt: uses the book excerpt first; if the excerpt does not cover the "
    "question, says so briefly before using general knowledge.\n"
    "- covers_must_cover: includes the points listed in must_cover.\n"
    "- spoken_style: short, natural to say aloud on a phone call; no markdown, lists or headings.\n"
    "- language_fit: English technical terms with a light Roman Urdu touch (Latin letters) when "
    "the user wrote Roman Urdu; plain English otherwise.\n"
    "Judge content only; ignore the order and length of the answers beyond the criteria. "
    "Reply with ONLY a JSON object mapping each answer label to its scores, for example: "
    '{"A": {"correctness": 4, "grounded_in_excerpt": 5, "covers_must_cover": 3, '
    '"spoken_style": 5, "language_fit": 4}, "B": {...}}. Scores are integers 1 to 5.'
)

_ROMAN_URDU_TEXT = (
    "kya hai nahi nahin samajh samjh mujhe yeh ye kaise kyun kyu aur matlab bhi mein se ko ka ki "
    "ke hota hoti hain tha thi acha theek batao samjhao"
)
_ROMAN_URDU_WORDS = frozenset(_ROMAN_URDU_TEXT.split())


def cost_usd(prompt_tokens: int, completion_tokens: int, price: tuple[float, float]) -> float:
    """Dollar cost of one request; price is (USD per 1M input tokens, USD per 1M output)."""
    return (prompt_tokens * price[0] + completion_tokens * price[1]) / 1_000_000


def worst_case_cost(est_prompt_tokens: int, max_tokens: int, price: tuple[float, float]) -> float:
    """Upper bound of a request's cost: the model uses every allowed output token."""
    return cost_usd(est_prompt_tokens, max_tokens, price)


def estimate_tokens(chars: int, chars_per_token: int = 4) -> int:
    return max(chars // chars_per_token, 0)


def tokens_per_second(completion_tokens: int, total_s: float, first_token_s: float | None) -> float:
    """Decode speed: tokens after the first one, divided by the time after the first token."""
    if first_token_s is None:
        return 0.0
    return completion_tokens / max(total_s - first_token_s, 1e-3)


def parse_sse_line(line: str) -> dict[str, Any] | None | str:
    """Parse one Server-Sent-Events line from a streaming chat completion.

    Returns the decoded JSON object for `data: {...}`, the string "DONE" for `data: [DONE]`,
    and None for blank lines, `:` comments (keep-alives) and anything unparsable.
    """
    line = line.strip()
    if not line or line.startswith(":") or not line.startswith("data:"):
        return None
    payload = line[len("data:") :].strip()
    if payload == "[DONE]":
        return "DONE"
    try:
        obj = json.loads(payload)
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


@dataclass
class StreamResult:
    text: str
    reasoning: str
    finish_reason: str | None
    first_token_s: float | None  # first non-empty content OR reasoning_content
    first_content_s: float | None  # first non-empty content (what TTS would speak)
    total_s: float
    prompt_tokens: int
    completion_tokens: int
    usage_estimated: bool


class StreamAccumulator:
    """Folds streamed chunks into text/reasoning/timings; the caller supplies the elapsed time.

    Taking `elapsed` as an argument (instead of reading a clock) keeps it deterministic to test.
    """

    def __init__(self) -> None:
        self.text: list[str] = []
        self.reasoning: list[str] = []
        self.finish_reason: str | None = None
        self.first_token_s: float | None = None
        self.first_content_s: float | None = None
        self.usage: dict[str, Any] | None = None

    def feed(self, chunk: dict[str, Any], elapsed: float) -> None:
        if "error" in chunk:
            raise RuntimeError(f"stream error: {str(chunk['error'])[:300]}")
        if isinstance(chunk.get("usage"), dict):
            self.usage = chunk["usage"]
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            content = delta.get("content") or ""
            reasoning = delta.get("reasoning_content") or delta.get("reasoning") or ""
            if reasoning:
                self.reasoning.append(reasoning)
            if content:
                self.text.append(content)
                if self.first_content_s is None:
                    self.first_content_s = elapsed
            if (content or reasoning) and self.first_token_s is None:
                self.first_token_s = elapsed
            if choice.get("finish_reason"):
                self.finish_reason = choice["finish_reason"]

    def finish(self, total_s: float, est_prompt_tokens: int) -> StreamResult:
        text, reasoning = "".join(self.text), "".join(self.reasoning)
        usage = self.usage or {}
        have_usage = isinstance(usage.get("completion_tokens"), int)
        if have_usage:
            prompt = int(usage.get("prompt_tokens") or est_prompt_tokens)
            completion = int(usage["completion_tokens"])
        else:
            prompt, completion = est_prompt_tokens, estimate_tokens(len(text) + len(reasoning))
        return StreamResult(
            text=text, reasoning=reasoning, finish_reason=self.finish_reason,
            first_token_s=self.first_token_s, first_content_s=self.first_content_s,
            total_s=total_s, prompt_tokens=prompt, completion_tokens=completion,
            usage_estimated=not have_usage,
        )  # fmt: skip


def build_tutor_messages(row: dict[str, Any]) -> list[dict[str, str]]:
    user = f"Book excerpt:\n{row['excerpt']}\n\nUser's doubt (spoken):\n{row['question']}"
    return [
        {"role": "system", "content": TUTOR_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]


def build_judge_messages(
    row: dict[str, Any], answers: list[tuple[str, str]]
) -> list[dict[str, str]]:
    def bullets(items: list[str]) -> str:
        return "\n".join(f"- {i}" for i in items) or "- (none)"

    parts = [
        f"Book excerpt:\n{row['excerpt']}",
        f"User's question:\n{row['question']}",
        f"must_cover:\n{bullets(row.get('must_cover', []))}",
        f"must_avoid:\n{bullets(row.get('must_avoid', []))}",
    ]
    parts += [f"### Answer {label}\n{text}" for label, text in answers]
    return [
        {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def parse_judge(json_text: str, labels: list[str]) -> dict[str, dict[str, int]]:
    """Validate the judge's JSON: every label present, every criterion an integer 1..5."""
    text = json_text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    elif "{" in text and "}" in text:
        text = text[text.index("{") : text.rindex("}") + 1]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"judge reply is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("judge reply must be a JSON object")
    out: dict[str, dict[str, int]] = {}
    for label in labels:
        entry = data.get(label)
        if not isinstance(entry, dict):
            raise ValueError(f"judge reply has no scores for answer {label}")
        scores: dict[str, int] = {}
        for crit in CRITERIA:
            value = entry.get(crit)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"answer {label}: {crit} is missing or not a number")
            if value != int(value) or not 1 <= value <= 5:
                raise ValueError(f"answer {label}: {crit}={value} is not an integer 1..5")
            scores[crit] = int(value)
        out[label] = scores
    return out


def anonymize(
    answers_by_model: dict[str, str], seed: str | int
) -> tuple[list[tuple[str, str]], dict[str, str]]:
    """Shuffle answers and give them labels A, B, ... so the judge cannot favour a model name.

    Deterministic for a seed (models are sorted first), so a re-run builds the same prompt.
    Returns ([(label, text)], {label: model}).
    """
    models = sorted(answers_by_model)
    random.Random(seed).shuffle(models)
    labels = [chr(ord("A") + i) for i in range(len(models))]
    answers = [(lab, answers_by_model[m]) for lab, m in zip(labels, models, strict=True)]
    return answers, dict(zip(labels, models, strict=True))


def is_roman_urdu(text: str) -> bool:
    words = re.findall(r"[a-z]+", text.lower())
    return sum(w in _ROMAN_URDU_WORDS for w in words) >= 3


def _median_p90(values: list[float]) -> tuple[float | None, float | None]:
    if not values:
        return None, None
    return float(statistics.median(values)), float(np.percentile(values, 90))


def summarize(
    records: list[dict[str, Any]],
    scores: dict[str, list[dict[str, int]]] | None = None,
    errors: dict[str, int] | None = None,
) -> dict[str, dict[str, Any]]:
    """Per-model statistics from generation records, judge scores and error counts."""
    scores, errors = scores or {}, errors or {}
    by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        by_model[rec["model"]].append(rec)
    out: dict[str, dict[str, Any]] = {}
    for model in sorted(set(by_model) | set(errors) | set(scores)):
        recs = by_model.get(model, [])
        ft_med, ft_p90 = _median_p90(
            [r["first_token_s"] for r in recs if r["first_token_s"] is not None]
        )
        fc_med, fc_p90 = _median_p90(
            [r["first_content_s"] for r in recs if r["first_content_s"] is not None]
        )
        tps = [r["tokens_per_s"] for r in recs if r.get("tokens_per_s")]
        judged = scores.get(model, [])
        judge: dict[str, float] = {}
        if judged:
            judge = {c: statistics.fmean(s[c] for s in judged) for c in CRITERIA}
            judge["overall"] = statistics.fmean(judge[c] for c in CRITERIA)
        out[model] = {
            "n": len(recs),
            "first_token_med": ft_med, "first_token_p90": ft_p90,
            "first_content_med": fc_med, "first_content_p90": fc_p90,
            "tokens_per_s_med": float(statistics.median(tps)) if tps else None,
            "cost_mean": statistics.fmean(r["cost_usd"] for r in recs) if recs else None,
            "judge": judge, "judged_n": len(judged), "errors": errors.get(model, 0),
        }  # fmt: skip
    return out
