"""Per-turn logs: timing and route of every answer, and the student's ratings. Never message text.

The app appends one row per turn to LATENCY_LOG_PATH (data/latency.csv) and one row per
rating to FEEDBACK_PATH (data/feedback.csv); both are gitignored. Phase 3 uses the first to
check the median time to answer stays under 10 seconds; Phase 5 reads both.
"""

from __future__ import annotations

import csv
import statistics
from datetime import datetime
from pathlib import Path

FIELDS = ["time", "route", "category", "reply_kind", "seconds", "model_seconds",
          "input_tokens", "output_tokens", "top_score"]


def turn_row(state: dict, seconds: float) -> dict:
    calls = state.get("llm_calls") or []
    top = state.get("top_score")
    return {
        "time": datetime.now().isoformat(timespec="seconds"),
        "route": " > ".join(state.get("route_trace") or []),
        "category": state.get("category") or "",
        "reply_kind": (state.get("reply") or {}).get("kind", ""),
        "seconds": round(seconds, 2),
        "model_seconds": round(sum(c.get("seconds", 0) for c in calls), 2),
        "input_tokens": sum(c.get("input_tokens", 0) for c in calls),
        "output_tokens": sum(c.get("output_tokens", 0) for c in calls),
        "top_score": "" if top is None else round(top, 3),
    }


FEEDBACK_FIELDS = ["time", "rating", "category", "route"]


def _append(path: Path, fields: list[str], row: dict) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        if new_file:
            writer.writeheader()
        writer.writerow(row)
    return row


def log_turn(path: Path, state: dict, seconds: float) -> dict:
    return _append(path, FIELDS, turn_row(state, seconds))


def log_feedback(path: Path, rating: int, category: str | None, route: list[str]) -> dict:
    """A 1-5 rating with the conversation's category and route, and nothing the student typed."""
    row = {"time": datetime.now().isoformat(timespec="seconds"), "rating": rating,
           "category": category or "", "route": " > ".join(route)}
    return _append(path, FEEDBACK_FIELDS, row)


def median_seconds(path: Path) -> float | None:
    if not path.exists():
        return None
    with path.open(newline="", encoding="utf-8") as handle:
        times = [float(r["seconds"]) for r in csv.DictReader(handle)]
    return statistics.median(times) if times else None
