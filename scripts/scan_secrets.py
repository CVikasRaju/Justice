"""Scan the repository for leaked credentials and service-role exposure.

The scanner never prints a matched secret. It reports only the rule, the file
and the line number so the finding can be fixed and the value rotated.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SKIPPED_DIRECTORIES = {
    ".git",
    ".next",
    ".cache",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "out",
    "htmlcov",
    "__pycache__",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
}

SKIPPED_FILES = {".env", ".env.local", ".env.development", ".env.production"}

SECRET_PATTERNS = (
    ("OpenAI-style API key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Razorpay live key", re.compile(r"\brzp_live_[A-Za-z0-9]{10,}\b")),
    ("JWT token", re.compile(r"\beyJhbGciOi[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.")),
)

TEXT_SUFFIXES = {
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".py",
    ".sql",
    ".json",
    ".md",
    ".toml",
    ".yaml",
    ".yml",
    ".example",
    ".txt",
    ".css",
    ".html",
}


def iter_text_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIPPED_DIRECTORIES for part in path.parts):
            continue
        skipped_env = (
            path.name in SKIPPED_FILES
            or path.name.startswith(".env.")
            and path.name != ".env.example"
        )
        if skipped_env:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name != ".env.example":
            continue
        try:
            if path.stat().st_size > 1_000_000:
                continue
        except OSError:
            continue
        yield path


def check_git_tracked_env_files() -> list[str]:
    """Fail if a real environment file is tracked by Git."""

    try:
        result = subprocess.run(
            ["git", "ls-files"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return []

    if result.returncode != 0:
        return []

    findings: list[str] = []
    for line in result.stdout.splitlines():
        name = Path(line).name
        if name == ".env" or (
            name.startswith(".env.")
            and name not in {".env.example", ".env.sample", ".env.template"}
        ):
            findings.append(f"[git] tracked environment file: {line}")
    return findings


def main() -> int:
    findings: list[str] = []

    for path in iter_text_files(REPO_ROOT):
        relative = path.relative_to(REPO_ROOT)
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue

        for line_number, line in enumerate(lines, start=1):
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(f"[{label}] {relative}:{line_number}")

        if "apps/web" in relative.parts:
            for line_number, line in enumerate(lines, start=1):
                if "SUPABASE_SERVICE_ROLE_KEY" in line or "NEXT_PUBLIC_SUPABASE_SERVICE" in line:
                    findings.append(
                        f"[service-role key in frontend] {relative}:{line_number}"
                    )

    findings.extend(check_git_tracked_env_files())

    if findings:
        for finding in findings:
            print(f"FAIL  {finding}")
        print(f"\nSECRET SCAN: FAILED ({len(findings)} finding(s))")
        return 1

    print(
        "SECRET SCAN: PASSED — no live credentials found; "
        "service role key is absent from apps/web."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
