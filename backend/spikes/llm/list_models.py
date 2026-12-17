"""List Nebius Token Factory models with prices (read-only, no tokens are used).

  uv run python -m spikes.llm.list_models

Calls GET /v1/models?verbose=true once, saves the raw list to
spikes/outputs/llm/models.json (git-ignored) and prints text models with their
price per million tokens, so the benchmark plan can use exact ids and prices.
The API key is read from backend/.env and is never printed.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
OUTPUT_DIR = BACKEND_DIR / "spikes" / "outputs" / "llm"
BASE_URL = "https://api.tokenfactory.nebius.com/v1"


def per_million(price_per_token: Any) -> float:
    """Nebius gives USD per token as a string ("0.00000003"); return USD per 1M tokens."""
    try:
        return float(price_per_token) * 1_000_000
    except (TypeError, ValueError):
        return float("nan")


def model_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for m in payload.get("data", []):
        pricing = m.get("pricing") or {}
        limits = m.get("per_request_limits") or {}
        rows.append(
            {
                "id": m.get("id", ""),
                "modality": (m.get("architecture") or {}).get("modality", ""),
                "context": m.get("context_length"),
                "in_per_m": per_million(pricing.get("prompt")),
                "out_per_m": per_million(pricing.get("completion")),
                "rpm": limits.get("requests_per_minute"),
            }
        )
    return sorted(rows, key=lambda r: r["id"].lower())


def main() -> int:
    load_dotenv(BACKEND_DIR / ".env")
    key = os.environ.get("NEBIUS_API_KEY", "").strip()
    if not key:
        print("NEBIUS_API_KEY is empty in backend/.env.")
        return 1
    resp = httpx.get(
        f"{BASE_URL}/models",
        params={"verbose": "true"},
        headers={"Authorization": f"Bearer {key}"},
        timeout=30,
    )
    if resp.status_code != 200:
        print(f"HTTP {resp.status_code}: {resp.text[:300]}")
        return 1
    payload = resp.json()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "models.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("| id | modality | context | $/M in | $/M out | rpm |")
    print("|---|---|--:|--:|--:|--:|")
    for r in model_rows(payload):
        print(
            f"| {r['id']} | {r['modality']} | {r['context']} "
            f"| {r['in_per_m']:.3f} | {r['out_per_m']:.3f} | {r['rpm']} |"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
