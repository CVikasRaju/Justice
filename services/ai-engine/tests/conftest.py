import os
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SUPABASE_URL", "https://test-project.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")
os.environ.setdefault("LLM_PROVIDER", "gemini")
os.environ.setdefault("CORS_ALLOWED_ORIGINS", '["http://localhost:3000"]')
os.environ.setdefault("EMBEDDINGS_PROVIDER", "local")

ROOT = Path(__file__).resolve().parents[3]

AUTH_STUB = """
CREATE SCHEMA IF NOT EXISTS auth;
CREATE TABLE IF NOT EXISTS auth.users (id uuid PRIMARY KEY);
CREATE OR REPLACE FUNCTION auth.uid() RETURNS uuid
LANGUAGE sql STABLE AS $$ SELECT NULL::uuid $$;
"""


@pytest.fixture(scope="session")
def postgres_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """Start a real PostgreSQL server and apply every migration in order."""

    import pgserver

    data_dir = tmp_path_factory.mktemp("nyayasetu-pg") / "data"
    server = pgserver.get_server(str(data_dir), cleanup_mode="delete")
    try:
        server.psql(AUTH_STUB)
        for migration in sorted((ROOT / "supabase" / "migrations").glob("*.sql")):
            server.psql(migration.read_text(encoding="utf-8"))
        url = server.get_uri()
        with psycopg.connect(url) as conn:
            function_count = conn.execute(
                "SELECT count(*) FROM pg_proc WHERE proname = 'hybrid_statute_search'"
            ).fetchone()
        if function_count is None or int(function_count[0]) == 0:
            raise RuntimeError("Migration did not create hybrid_statute_search")
        yield url
    finally:
        server.cleanup()


@pytest.fixture()
def phase2(seeded_database: str):
    from tests.phase2_support import build_harness

    harness = build_harness(seeded_database)
    try:
        yield harness
    finally:
        harness.close()


@pytest.fixture(scope="session")
def seeded_database(postgres_url: str) -> str:
    """Ingest the verified seed corpus once for all integration tests."""

    from ingestion.embeddings import LocalHashEmbedder
    from ingestion.ingest_cli import ingest_seed_data

    ingest_seed_data(
        ROOT / "supabase" / "seed",
        postgres_url,
        LocalHashEmbedder(),
    )
    return postgres_url
