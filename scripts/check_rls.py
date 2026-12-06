"""Verify Row-Level Security coverage for every committed migration.

This check is intentionally static: it parses the committed migration and fails
if any table is created without RLS, or if any table has no policy at all.
It runs without a database so it can gate every pull request.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = REPO_ROOT / "supabase" / "migrations"

EXPECTED_TABLES = (
    "profiles",
    "consent_records",
    "statute_chunks",
    "statutory_crosswalk",
    "cases",
    "case_documents",
    "case_analyses",
    "advocate_directory",
    "subscriptions",
    "audit_logs",
    "billing_events",
    "billing_invoices",
)

IDENTIFIER = r"[a-z_][a-z0-9_]*"


def strip_sql_comments(sql: str) -> str:
    """Remove line comments so commented-out SQL cannot satisfy a check."""

    return re.sub(r"--[^\n]*", "", sql)


def main() -> int:
    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not migration_files:
        print(f"FAIL  no migrations found in: {MIGRATIONS_DIR}")
        return 1

    sql = "\n".join(
        strip_sql_comments(path.read_text(encoding="utf-8"))
        for path in migration_files
    )

    created_tables = sorted(
        {
            name.lower()
            for name in re.findall(
                rf"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?public\.({IDENTIFIER})",
                sql,
                flags=re.IGNORECASE,
            )
        }
    )
    rls_enabled = {
        name.lower()
        for name in re.findall(
            rf"ALTER\s+TABLE\s+public\.({IDENTIFIER})\s+ENABLE\s+ROW\s+LEVEL\s+SECURITY",
            sql,
            flags=re.IGNORECASE,
        )
    }
    policies: dict[str, int] = {}
    for table in re.findall(
        rf"CREATE\s+POLICY\s+.+?\s+ON\s+public\.({IDENTIFIER})",
        sql,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        key = table.lower()
        policies[key] = policies.get(key, 0) + 1

    failures: list[str] = []

    print(
        "Migrations: "
        + ", ".join(path.name for path in migration_files)
    )
    print(f"Tables created: {len(created_tables)}")

    missing_tables = sorted(set(EXPECTED_TABLES) - set(created_tables))
    unexpected_tables = sorted(set(created_tables) - set(EXPECTED_TABLES))
    if missing_tables:
        failures.append(f"missing tables: {', '.join(missing_tables)}")
    if unexpected_tables:
        failures.append(f"unexpected tables: {', '.join(unexpected_tables)}")

    for table in EXPECTED_TABLES:
        if table not in rls_enabled:
            failures.append(f"{table}: RLS not enabled")
        if policies.get(table, 0) == 0:
            failures.append(f"{table}: no RLS policy")
        else:
            status = "PASS" if table in rls_enabled else "FAIL"
            print(f"{status}  {table}: RLS enabled, {policies[table]} policy(ies)")

    print()
    if failures:
        for failure in failures:
            print(f"FAIL  {failure}")
        print(f"\nRLS COVERAGE: FAILED ({len(failures)} issue(s))")
        return 1

    print(
        f"RLS COVERAGE: PASSED — {len(EXPECTED_TABLES)}/{len(EXPECTED_TABLES)} "
        "tables have RLS enabled and at least one policy."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
