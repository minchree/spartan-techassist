"""Retrieval eval: does the right official page come back for student-style questions?

Runs every case in eval/retrieval_cases.yaml through `retrieve()` with the category Intake
would assign, and reports hit@1 and hit@3: the share of questions whose expected page is
the first passage, or among the first three. Target: hit@3 >= 80%.

    .venv\\Scripts\\python -m eval.retrieval_eval      # writes eval/results/retrieval.md
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import yaml

from techassist.config import PROJECT_ROOT
from techassist.rag.retrieve import retrieve

CASES_PATH = PROJECT_ROOT / "eval" / "retrieval_cases.yaml"
RESULTS_PATH = PROJECT_ROOT / "eval" / "results" / "retrieval.md"
TARGET_HIT_AT_3 = 0.80


def hit_at_k(urls: list[str], expected: list[str], k: int) -> bool:
    """True when any acceptable page is among the first k retrieved passages."""
    return any(url in expected for url in urls[:k])


def load_cases(path: Path = CASES_PATH) -> list[dict]:
    return list((yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("cases", []))


def evaluate(cases: list[dict], collection=None, k: int = 3) -> dict:
    rows = []
    for case in cases:
        passages = retrieve(case["question"], category=case.get("category"), k=k,
                            collection=collection)
        urls = [p.url for p in passages]
        rows.append(
            {
                **case,
                "top": [(p.title, p.url, p.score) for p in passages],
                "hit@1": hit_at_k(urls, case["expected"], 1),
                "hit@3": hit_at_k(urls, case["expected"], 3),
            }
        )
    count = len(rows) or 1
    return {
        "cases": len(rows),
        "hit@1": sum(r["hit@1"] for r in rows) / count,
        "hit@3": sum(r["hit@3"] for r in rows) / count,
        "rows": rows,
        "misses": [r["question"] for r in rows if not r["hit@3"]],
    }


def _short(url: str) -> str:
    return url.split("://", 1)[-1].replace("www.sjsu.edu/", "sjsu.edu/")


def to_markdown(report: dict) -> str:
    verdict = "meets" if report["hit@3"] >= TARGET_HIT_AT_3 else "misses"
    lines = [
        "# Retrieval eval",
        "",
        f"Run {date.today().isoformat()} on {report['cases']} questions from "
        "`eval/retrieval_cases.yaml`, each retrieved with the category Intake would assign "
        "(that category plus GENERAL pages), k = 3.",
        "",
        "| Metric | Result | Target |",
        "|---|---|---|",
        f"| hit@1 | {report['hit@1']:.0%} | |",
        f"| hit@3 | {report['hit@3']:.0%} | ≥ 80% ({verdict}) |",
        "",
        "## Every question",
        "",
        "| # | Question | Category | Hit@1 | Hit@3 | Top passage (score) |",
        "|---|---|---|---|---|---|",
    ]
    for number, row in enumerate(report["rows"], 1):
        title, url, score = row["top"][0] if row["top"] else ("none", "", 0.0)
        lines.append(
            f"| {number} | {row['question']} | {row.get('category') or '—'} | "
            f"{'yes' if row['hit@1'] else 'no'} | {'yes' if row['hit@3'] else 'no'} | "
            f"{title} ({score:.2f}) |"
        )
    lines += ["", "## Misses", ""]
    misses = [r for r in report["rows"] if not r["hit@3"]]
    if not misses:
        lines.append("None: every expected page was in the top three.")
    for row in misses:
        got = "; ".join(f"{_short(u)} ({s:.2f})" for _, u, s in row["top"])
        want = "; ".join(_short(u) for u in row["expected"])
        lines.append(f"- **{row['question']}** expected {want}; got {got}")
        if row.get("note"):
            lines.append(f"  - Why: {row['note']}")
    return "\n".join(lines) + "\n"


def main() -> int:
    report = evaluate(load_cases())
    RESULTS_PATH.write_text(to_markdown(report), encoding="utf-8")
    print(f"hit@1 {report['hit@1']:.0%}  hit@3 {report['hit@3']:.0%}  "
          f"({report['cases']} cases) -> {RESULTS_PATH.relative_to(PROJECT_ROOT)}")
    for miss in report["misses"]:
        print(f"  miss: {miss}")
    return 0 if report["hit@3"] >= TARGET_HIT_AT_3 else 1


if __name__ == "__main__":
    sys.exit(main())
