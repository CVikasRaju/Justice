from collections.abc import Sequence
from pathlib import Path

import httpx
import psycopg
import pytest

from ingestion.chunker import build_chunks
from ingestion.embeddings import LocalHashEmbedder
from ingestion.ingest_cli import (
    checkpoint_key,
    embed_batch_with_backoff,
    ingest_seed_data,
    load_checkpoint,
    load_seed_data,
    main,
    save_checkpoint,
)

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


class _FlakyEmbedder:
    dimension = 4

    def __init__(self, failure_statuses: Sequence[int]) -> None:
        self._failures = list(failure_statuses)
        self.calls = 0

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        if self.calls <= len(self._failures):
            status = self._failures[self.calls - 1]
            request = httpx.Request("POST", "https://embeddings.test/batch")
            response = httpx.Response(status, request=request)
            raise httpx.HTTPStatusError(
                "embedding failure",
                request=request,
                response=response,
            )
        return [[0.0, 0.0, 0.0, 1.0] for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        del text
        return [0.0, 0.0, 0.0, 1.0]

    def close(self) -> None:
        return None


class _CountingEmbedder:
    def __init__(self, inner: LocalHashEmbedder) -> None:
        self._inner = inner
        self.calls = 0

    @property
    def dimension(self) -> int:
        return self._inner.dimension

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        return self._inner.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._inner.embed_query(text)

    def close(self) -> None:
        return None


def test_embedding_retries_429_and_5xx_with_exponential_backoff() -> None:
    embedder = _FlakyEmbedder([429, 503])
    delays: list[float] = []

    vectors = embed_batch_with_backoff(
        embedder,
        ["legal text one", "legal text two"],
        max_retries=3,
        base_delay=0.5,
        sleeper=delays.append,
    )

    assert len(vectors) == 2
    assert embedder.calls == 3
    assert delays == [0.5, 1.0]


def test_embedding_does_not_retry_a_client_error() -> None:
    embedder = _FlakyEmbedder([400])
    delays: list[float] = []

    with pytest.raises(httpx.HTTPStatusError):
        embed_batch_with_backoff(
            embedder,
            ["legal text"],
            max_retries=3,
            base_delay=0.5,
            sleeper=delays.append,
        )

    assert embedder.calls == 1
    assert delays == []


def test_checkpoint_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "checkpoint.json"

    assert load_checkpoint(None) == set()
    assert load_checkpoint(path) == set()

    save_checkpoint(path, {"BNS_2023::318", "BNS_2023::1"})

    assert load_checkpoint(path) == {"BNS_2023::318", "BNS_2023::1"}


def test_checkpointed_ingestion_skips_completed_sections(
    seeded_database: str,
    tmp_path: Path,
) -> None:
    statutes, _ = load_seed_data(ROOT / "supabase" / "seed")
    chunks = build_chunks(statutes)
    checkpoint = tmp_path / "checkpoint.json"
    save_checkpoint(
        checkpoint,
        {
            checkpoint_key(chunk.act_code, chunk.section_number)
            for chunk in chunks
        },
    )
    embedder = _CountingEmbedder(LocalHashEmbedder())

    summary = ingest_seed_data(
        ROOT / "supabase" / "seed",
        seeded_database,
        embedder,
        checkpoint_file=checkpoint,
    )

    assert summary.skipped == len(chunks)
    assert embedder.calls == 0


def test_cli_dry_run_filters_law_pack(capsys) -> None:
    exit_code = main(
        [
            "--dry-run",
            "--seed-dir",
            str(ROOT / "supabase" / "seed"),
            "--law-pack",
            "CONSTITUTION",
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "DRY RUN:" in captured.out
    assert "no database writes" in captured.out


def test_cli_dry_run_accepts_a_parsed_source_dir(tmp_path: Path) -> None:
    from ingestion.pdf_parser import parse_pdf, write_corpus_json
    from tests.test_pdf_parser import _act_pdf

    write_corpus_json(parse_pdf(_act_pdf(tmp_path)), tmp_path / "corpus")

    exit_code = main(
        ["--dry-run", "--source-dir", str(tmp_path / "corpus")]
    )

    assert exit_code == 0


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
