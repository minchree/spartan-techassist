"""Calibrate RETRIEVAL_MIN_SCORE: the top-passage score below which Knowledge declines.

Scores in-scope questions (with their category, as Knowledge retrieves them) and off-topic
questions (with no filter, their worst case) from eval/threshold_questions.yaml, then picks
the cutoff that misfiles the fewest questions, preferring the widest gap on ties.

    .venv\\Scripts\\python -m eval.calibrate_threshold    # writes eval/results/threshold.md
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import yaml

from techassist.config import PROJECT_ROOT
from techassist.rag.retrieve import retrieve

QUESTIONS_PATH = PROJECT_ROOT / "eval" / "threshold_questions.yaml"
RESULTS_PATH = PROJECT_ROOT / "eval" / "results" / "threshold.md"


def _errors(cutoff: float, in_scores: list[float], off_scores: list[float]) -> int:
    return sum(s < cutoff for s in in_scores) + sum(s >= cutoff for s in off_scores)


def pick_threshold(in_scores: list[float], off_scores: list[float]) -> float:
    """The cutoff that best separates in-scope from off-topic top scores.

    Candidates sit midway between neighbouring observed scores (and just outside the
    range). The winner misfiles the fewest questions; ties go to the candidate farthest
    from any observed score, so a small shift in scores is least likely to flip a case.
    """
    if not in_scores or not off_scores:
        raise ValueError("need at least one in-scope and one off-topic score")
    values = sorted(set(in_scores) | set(off_scores))
    candidates = [(a + b) / 2 for a, b in zip(values, values[1:])]
    candidates += [values[0] - 0.05, values[-1] + 0.05]

    def rank(cutoff: float) -> tuple[int, float, float]:
        margin = min(abs(cutoff - s) for s in values)
        return (_errors(cutoff, in_scores, off_scores), -margin, cutoff)

    return round(min(candidates, key=rank), 3)


def load_questions(path: Path = QUESTIONS_PATH) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {"in_scope": data.get("in_scope", []), "off_topic": data.get("off_topic", [])}


def score_questions(questions: dict, collection=None) -> list[dict]:
    rows = []
    for group in ("in_scope", "off_topic"):
        for item in questions[group]:
            category = item.get("category") if group == "in_scope" else None
            top = retrieve(item["question"], category=category, k=1, collection=collection)
            rows.append(
                {
                    "group": group,
                    "question": item["question"],
                    "category": category,
                    "score": top[0].score if top else 0.0,
                    "title": top[0].title if top else "none",
                }
            )
    return rows


def _histogram(scores: list[float], cutoff: float) -> list[str]:
    lines = []
    for low in [x / 20 for x in range(0, 20)]:
        count = sum(low <= s < low + 0.05 for s in scores)
        if count:
            mark = "  <- cutoff" if low <= cutoff < low + 0.05 else ""
            lines.append(f"{low:.2f}–{low + 0.05:.2f}  {'#' * count}{mark}")
    return lines


def to_markdown(rows: list[dict], cutoff: float) -> str:
    in_scores = sorted((r["score"] for r in rows if r["group"] == "in_scope"), reverse=True)
    off_scores = sorted((r["score"] for r in rows if r["group"] == "off_topic"), reverse=True)
    missed_in = sum(s < cutoff for s in in_scores)
    passed_off = sum(s >= cutoff for s in off_scores)
    gap_low, gap_high = max(off_scores), min(in_scores)
    lines = [
        "# Retrieval score threshold",
        "",
        f"Run {date.today().isoformat()}. Score = 1 − cosine distance of the top passage "
        "(all-MiniLM-L6-v2, Chroma cosine space).",
        "",
        f"- In-scope questions: {len(in_scores)}, retrieved with their category plus GENERAL.",
        f"- Off-topic questions: {len(off_scores)}, retrieved with no filter (their highest "
        "possible score).",
        f"- **Chosen `RETRIEVAL_MIN_SCORE` = {cutoff:.2f}.** In-scope below it: {missed_in}. "
        f"Off-topic at or above it: {passed_off}.",
        f"- Highest off-topic score {gap_low:.3f}; lowest in-scope score {gap_high:.3f}.",
        "",
        "How it was chosen: every midpoint between neighbouring scores was tried; the cutoff "
        "that misfiles the fewest questions wins, and ties go to the one farthest from any "
        "score. The value in `.env.example` and `config.py` is this cutoff rounded to two "
        "decimals, which classifies every question the same way.",
        "",
        "This cutoff is the second line of defence. Intake labels out-of-scope messages "
        "UNKNOWN and routes them to the polite out-of-scope reply before any retrieval, so an "
        "off-topic question only meets this check if Intake misfiles it.",
        "",
        "## Distributions",
        "",
        "In-scope (each # is one question):",
        "",
        "```",
        *_histogram(in_scores, cutoff),
        "```",
        "",
        "Off-topic:",
        "",
        "```",
        *_histogram(off_scores, cutoff),
        "```",
        "",
        "| Group | Scores, highest first |",
        "|---|---|",
        f"| In-scope | {', '.join(f'{s:.3f}' for s in in_scores)} |",
        f"| Off-topic | {', '.join(f'{s:.3f}' for s in off_scores)} |",
        "",
        "## Every question",
        "",
        "| Group | Question | Category | Top score | Top passage | Answered? |",
        "|---|---|---|---|---|---|",
    ]
    for row in sorted(rows, key=lambda r: (r["group"], -r["score"])):
        answered = "yes" if row["score"] >= cutoff else "no"
        group = "in-scope" if row["group"] == "in_scope" else "off-topic"
        lines.append(
            f"| {group} | {row['question']} | {row['category'] or '—'} | {row['score']:.3f} | "
            f"{row['title']} | {answered} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    rows = score_questions(load_questions())
    in_scores = [r["score"] for r in rows if r["group"] == "in_scope"]
    off_scores = [r["score"] for r in rows if r["group"] == "off_topic"]
    cutoff = pick_threshold(in_scores, off_scores)
    RESULTS_PATH.write_text(to_markdown(rows, cutoff), encoding="utf-8")
    print(f"cutoff {cutoff:.3f}; in-scope {min(in_scores):.3f}..{max(in_scores):.3f}; "
          f"off-topic {min(off_scores):.3f}..{max(off_scores):.3f} "
          f"-> {RESULTS_PATH.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
