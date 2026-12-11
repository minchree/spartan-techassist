"""Copy star ratings from the hosted app (GitHub) into eval/results/tester_ratings.csv.

    .venv\\Scripts\\python -m eval.pull_ratings
    .venv\\Scripts\\python -m eval.run_eval --summary-only   # then rebuild the summary

The hosted app (FEEDBACK_BACKEND=github) saves each rating as a comment on the "TechAssist
tester ratings" issue in GITHUB_TICKETS_REPO; see techassist/ratings.py. This reads them with
GITHUB_TOKEN from .env and adds the ones the CSV doesn't have yet, so pulling twice is safe.
Ratings saved on this computer during in-person sessions are already in the CSV.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from eval.run_eval import TESTER_RATINGS_PATH
from techassist import ratings
from techassist.config import load_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=TESTER_RATINGS_PATH,
                        help="the ratings CSV to add to (default: %(default)s)")
    args = parser.parse_args(argv)

    settings = load_settings()
    missing = [name for name, value in (("GITHUB_TOKEN", settings.github_token),
                                        ("GITHUB_TICKETS_REPO", settings.github_tickets_repo))
               if not value]
    if missing:
        print(f"Set {' and '.join(missing)} in .env first. Steps: docs/SETUP_KEYS.md.",
              file=sys.stderr)
        return 1
    try:
        rows = ratings.github_store(settings).fetch_all()
    except ratings.RatingsError as error:
        print(error, file=sys.stderr)
        return 1
    added = ratings.write_ratings(args.out, rows)
    print(f"{len(rows)} ratings on GitHub, {added} new -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
