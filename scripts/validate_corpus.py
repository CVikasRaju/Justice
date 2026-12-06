"""Audit parsed statute JSON before ingestion. Exits non-zero on any issue."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SERVICE_ROOT = REPO_ROOT / "services" / "ai-engine"
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

from ingestion.corpus_validator import (  # noqa: E402
    validate_corpus_files,
)


def _expand(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            files.extend(sorted(path.glob("*.json")))
        elif path.is_file():
            files.append(path)
        else:
            raise FileNotFoundError(f"Corpus path does not exist: {path}")
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate parsed bare-act JSON corpora before ingestion",
    )
    parser.add_argument(
        "--corpus",
        nargs="+",
        type=Path,
        default=[REPO_ROOT / "data" / "corpus"],
        help="Corpus JSON files or directories",
    )
    parser.add_argument(
        "--crosswalk",
        nargs="*",
        type=Path,
        default=[
            REPO_ROOT / "supabase" / "seed" / "ipc_bns_crpc_bnss_crosswalk.json"
        ],
        help="Crosswalk JSON files or directories",
    )
    args = parser.parse_args(argv)

    try:
        corpus_files = _expand(args.corpus)
        crosswalk_files = _expand([path for path in args.crosswalk if path.exists()])
    except FileNotFoundError as exc:
        print(f"FAIL  {exc}")
        return 1

    if not corpus_files:
        print("FAIL  no corpus JSON files found")
        return 1

    report = validate_corpus_files(corpus_files, crosswalk_files)
    print(f"Corpus files: {len(corpus_files)}")
    print(f"Crosswalk files: {len(crosswalk_files)}")
    print(f"Statute records: {report.statutes}")
    print(f"Crosswalk rows: {report.crosswalks}")

    if report.issues:
        for issue in report.issues:
            print(f"FAIL  {issue.render()}")
        print(f"\nCORPUS VALIDATION: FAILED ({len(report.issues)} issue(s))")
        return 1

    print("\nCORPUS VALIDATION: PASSED — no duplicates, truncation or dangling targets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
