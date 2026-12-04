from pathlib import Path

import psycopg

from ingestion.embeddings import LocalHashEmbedder
from ingestion.ingest_cli import ingest_seed_data, load_seed_data

ROOT = Path(__file__).resolve().parents[3]


def test_ingestion_stores_every_seed_record(seeded_database):
    with psycopg.connect(seeded_database) as conn:
        statute_count = conn.execute("SELECT count(*) FROM public.statute_chunks").fetchone()
        crosswalk_count = conn.execute(
            "SELECT count(*) FROM public.statutory_crosswalk"
        ).fetchone()
        dimensions = conn.execute(
            "SELECT min(vector_dims(embedding)), max(vector_dims(embedding)) "
            "FROM public.statute_chunks"
        ).fetchone()

    assert statute_count is not None and int(statute_count[0]) == 57
    assert crosswalk_count is not None and int(crosswalk_count[0]) == 66
    assert dimensions is not None
    assert int(dimensions[0]) == 1536
    assert int(dimensions[1]) == 1536


def test_ingestion_preserves_canonical_statute_text(seeded_database):
    statutes, _ = load_seed_data(ROOT / "supabase" / "seed")
    expected = next(
        record
        for record in statutes
        if record.act_code == "BNS_2023" and record.section_number == "318"
    )
    with psycopg.connect(seeded_database) as conn:
        row = conn.execute(
            "SELECT content FROM public.statute_chunks "
            "WHERE act_code = %s AND section_number = %s",
            ("BNS_2023", "318"),
        ).fetchone()

    assert row is not None
    assert row[0] == expected.content


def test_ingestion_is_idempotent(seeded_database):
    summary = ingest_seed_data(
        ROOT / "supabase" / "seed",
        seeded_database,
        LocalHashEmbedder(),
    )
    assert summary.statutes == 57
    assert summary.chunks == 57
    assert summary.crosswalks == 66

    with psycopg.connect(seeded_database) as conn:
        statute_count = conn.execute("SELECT count(*) FROM public.statute_chunks").fetchone()
        duplicate = conn.execute(
            "SELECT count(*) FROM ("
            "SELECT act_code, section_number, count(*) AS n "
            "FROM public.statute_chunks GROUP BY act_code, section_number HAVING count(*) > 1"
            ") AS duplicates"
        ).fetchone()

    assert statute_count is not None and int(statute_count[0]) == 57
    assert duplicate is not None and int(duplicate[0]) == 0


def test_hybrid_search_function_exists(seeded_database):
    with psycopg.connect(seeded_database) as conn:
        row = conn.execute(
            "SELECT count(*) FROM pg_proc WHERE proname = 'hybrid_statute_search'"
        ).fetchone()
    assert row is not None and int(row[0]) == 1


def test_crosswalk_contains_ipc_420_to_bns_318(seeded_database):
    with psycopg.connect(seeded_database) as conn:
        row = conn.execute(
            "SELECT new_act_code, new_section FROM public.statutory_crosswalk "
            "WHERE old_act_code = %s AND old_section = %s",
            ("IPC_1860", "420"),
        ).fetchone()
    assert row is not None
    assert row[0] == "BNS_2023"
    assert row[1] == "318"
