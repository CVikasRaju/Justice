"""CLI and reusable functions for ingesting verified bare-Act seed data."""

from __future__ import annotations

import argparse
import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from app.config import get_settings
from ingestion.chunker import StatuteChunk, StatuteSeedRecord, build_chunks
from ingestion.embeddings import EmbeddingProvider, build_embedder
from rag.repository import CrosswalkRecord, vector_literal

logger = logging.getLogger(__name__)

DEFAULT_SEED_DIR = Path(__file__).resolve().parents[3] / "supabase" / "seed"


@dataclass(frozen=True)
class IngestionSummary:
    statutes: int
    chunks: int
    crosswalks: int


def load_seed_data(seed_dir: Path) -> tuple[list[StatuteSeedRecord], list[CrosswalkRecord]]:
    """Load statute records and crosswalk rows from every JSON seed dataset."""

    statutes: list[StatuteSeedRecord] = []
    crosswalks: list[CrosswalkRecord] = []

    for path in sorted(seed_dir.glob("*.json")):
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError(f"Seed file is not a JSON object: {path}")
        records: list[dict[str, Any]] = []
        direct = payload.get("records")
        if isinstance(direct, list):
            records.extend(item for item in direct if isinstance(item, dict))
        for act in payload.get("acts", []):
            if isinstance(act, dict) and isinstance(act.get("records"), list):
                records.extend(item for item in act["records"] if isinstance(item, dict))

        for record in records:
            if "old_act_code" in record:
                crosswalks.append(
                    CrosswalkRecord(
                        old_act_code=str(record["old_act_code"]),
                        old_section=str(record["old_section"]),
                        new_act_code=str(record["new_act_code"]),
                        new_section=str(record["new_section"]),
                        change_summary=str(record.get("change_summary", "")),
                        punishment_delta=(
                            str(record["punishment_delta"])
                            if record.get("punishment_delta") is not None
                            else None
                        ),
                        procedural_delta=(
                            str(record["procedural_delta"])
                            if record.get("procedural_delta") is not None
                            else None
                        ),
                    )
                )
                continue

            metadata = record.get("metadata")
            statutes.append(
                StatuteSeedRecord(
                    act_code=str(record["act_code"]),
                    act_name=str(record["act_name"]),
                    section_number=str(record["section_number"]),
                    heading=str(record["heading"]),
                    content=str(record["content"]),
                    status=str(record.get("status", "ACTIVE")),
                    law_pack=str(record["law_pack"]),
                    metadata=metadata if isinstance(metadata, dict) else {},
                )
            )

    return statutes, crosswalks


def _upsert_chunks(
    conn: psycopg.Connection[Any],
    chunks: Sequence[StatuteChunk],
    embeddings: Sequence[Sequence[float]],
) -> None:
    if len(chunks) != len(embeddings):
        raise ValueError("Every chunk must have exactly one embedding")
    sql = (
        "INSERT INTO public.statute_chunks "
        "(law_pack, act_code, act_name, section_number, heading, content, status, "
        "metadata, embedding) VALUES (%s, %s, %s, %s, %s, %s, "
        "%s::public.statute_status, %s, %s::vector) "
        "ON CONFLICT (act_code, section_number) DO UPDATE SET "
        "law_pack = EXCLUDED.law_pack, act_name = EXCLUDED.act_name, "
        "heading = EXCLUDED.heading, content = EXCLUDED.content, "
        "status = EXCLUDED.status, metadata = EXCLUDED.metadata, "
        "embedding = EXCLUDED.embedding"
    )
    with conn.cursor() as cursor:
        for chunk, embedding in zip(chunks, embeddings, strict=True):
            cursor.execute(
                sql,
                (
                    chunk.law_pack,
                    chunk.act_code,
                    chunk.act_name,
                    chunk.section_number,
                    chunk.heading,
                    chunk.content,
                    chunk.status,
                    Jsonb(chunk.metadata),
                    vector_literal(embedding),
                ),
            )


def _upsert_crosswalk(
    conn: psycopg.Connection[Any],
    crosswalks: Sequence[CrosswalkRecord],
) -> None:
    sql = (
        "INSERT INTO public.statutory_crosswalk "
        "(old_act_code, old_section, new_act_code, new_section, change_summary, "
        "punishment_delta, procedural_delta) VALUES (%s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (old_act_code, old_section, new_act_code, new_section) "
        "DO UPDATE SET change_summary = EXCLUDED.change_summary, "
        "punishment_delta = EXCLUDED.punishment_delta, "
        "procedural_delta = EXCLUDED.procedural_delta"
    )
    with conn.cursor() as cursor:
        for item in crosswalks:
            cursor.execute(
                sql,
                (
                    item.old_act_code,
                    item.old_section,
                    item.new_act_code,
                    item.new_section,
                    item.change_summary,
                    item.punishment_delta,
                    item.procedural_delta,
                ),
            )


def ingest_seed_data(
    seed_dir: Path,
    database_url: str,
    embedder: EmbeddingProvider,
    batch_size: int = 64,
) -> IngestionSummary:
    """Chunk, embed and idempotently upsert the full seed corpus."""

    statutes, crosswalks = load_seed_data(seed_dir)
    chunks = build_chunks(statutes)
    texts = [chunk.embedding_text for chunk in chunks]

    embeddings: list[list[float]] = []
    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        vectors = embedder.embed_documents(batch)
        if len(vectors) != len(batch):
            raise ValueError("Embedding provider returned a mismatched batch")
        for vector in vectors:
            if len(vector) != embedder.dimension:
                raise ValueError("Embedding dimension does not match configuration")
        embeddings.extend(vectors)

    with psycopg.connect(database_url) as conn:
        _upsert_chunks(conn, chunks, embeddings)
        _upsert_crosswalk(conn, crosswalks)

    logger.info(
        "ingestion_completed",
        extra={
            "statutes": len(statutes),
            "chunks": len(chunks),
            "crosswalks": len(crosswalks),
        },
    )
    return IngestionSummary(
        statutes=len(statutes),
        chunks=len(chunks),
        crosswalks=len(crosswalks),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest verified NyayaSetu statute seeds")
    parser.add_argument("--seed-dir", type=Path, default=DEFAULT_SEED_DIR)
    parser.add_argument("--database-url", default=None)
    parser.add_argument(
        "--embedder",
        choices=["local", "gemini", "openai"],
        default=None,
        help="Override EMBEDDINGS_PROVIDER (local is offline-only)",
    )
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")

    if args.dry_run:
        statutes, crosswalks = load_seed_data(args.seed_dir)
        print(
            f"DRY RUN: {len(statutes)} statute records, "
            f"{len(crosswalks)} crosswalk rows, no database writes"
        )
        return 0

    settings = get_settings()
    database_url = args.database_url
    if database_url is None and settings.database_url is not None:
        database_url = settings.database_url.get_secret_value()
    if not database_url:
        parser.error("--database-url or DATABASE_URL is required")

    provider = args.embedder or settings.embeddings_provider
    api_key = (
        settings.embeddings_api_key.get_secret_value()
        if settings.embeddings_api_key is not None
        else None
    )
    base_url = (
        str(settings.embeddings_base_url)
        if settings.embeddings_base_url is not None
        else None
    )

    embedder = build_embedder(
        provider,
        api_key=api_key,
        model=settings.embeddings_model,
        dimension=settings.embeddings_dimension,
        base_url=base_url,
    )
    try:
        summary = ingest_seed_data(
            args.seed_dir,
            database_url,
            embedder,
            batch_size=args.batch_size,
        )
    finally:
        embedder.close()

    print(
        f"INGESTED: {summary.statutes} statutes, {summary.chunks} chunks, "
        f"{summary.crosswalks} crosswalk rows"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
