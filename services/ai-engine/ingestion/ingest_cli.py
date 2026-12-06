"""CLI and reusable functions for ingesting verified bare-Act seed data."""

from __future__ import annotations

import argparse
import json
import logging
import os
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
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
    skipped: int = 0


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


RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


def checkpoint_key(act_code: str, section_number: str) -> str:
    return f"{act_code}::{section_number}"


def load_checkpoint(path: Path | None) -> set[str]:
    """Read completed (act_code, section_number) keys from an earlier run."""

    if path is None or not path.is_file():
        return set()
    try:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Checkpoint file is not valid JSON: {path}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"Checkpoint file is not a JSON object: {path}")
    completed = payload.get("completed")
    if not isinstance(completed, list):
        return set()
    return {str(item) for item in completed}


def save_checkpoint(path: Path, completed: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.tmp")
    temporary.write_text(
        json.dumps({"completed": sorted(completed)}, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def embed_batch_with_backoff(
    embedder: EmbeddingProvider,
    batch: Sequence[str],
    *,
    max_retries: int = 5,
    base_delay: float = 1.0,
    sleeper: Callable[[float], None] = time.sleep,
) -> list[list[float]]:
    """Retry 429/5xx embedding failures with capped exponential backoff."""

    for attempt in range(max_retries + 1):
        try:
            vectors = embedder.embed_documents(batch)
        except httpx.HTTPStatusError as exc:
            if (
                exc.response.status_code not in RETRYABLE_STATUS
                or attempt == max_retries
            ):
                raise
        except httpx.TransportError:
            if attempt == max_retries:
                raise
        else:
            if len(vectors) != len(batch):
                raise ValueError("Embedding provider returned a mismatched batch")
            for vector in vectors:
                if len(vector) != embedder.dimension:
                    raise ValueError(
                        "Embedding dimension does not match configuration"
                    )
            return vectors

        sleeper(min(base_delay * (2**attempt), 30.0))

    raise AssertionError("embedding retry loop exhausted")


def ingest_seed_data(
    seed_dir: Path,
    database_url: str,
    embedder: EmbeddingProvider,
    batch_size: int = 64,
    *,
    law_pack: str | None = None,
    checkpoint_file: Path | None = None,
    max_retries: int = 5,
    retry_base_delay: float = 1.0,
    sleeper: Callable[[float], None] = time.sleep,
) -> IngestionSummary:
    """Chunk, embed and idempotently upsert the full seed corpus.

    Each batch commits and checkpoints independently, so an interrupted
    full-corpus run resumes without re-embedding completed sections. The
    `(act_code, section_number)` upsert keeps reruns idempotent.
    """

    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")

    statutes, crosswalks = load_seed_data(seed_dir)
    if law_pack is not None:
        statutes = [item for item in statutes if item.law_pack == law_pack]
        act_codes = {item.act_code for item in statutes}
        crosswalks = [
            item for item in crosswalks if item.new_act_code in act_codes
        ]

    chunks = build_chunks(statutes)
    completed = load_checkpoint(checkpoint_file)
    pending = [
        chunk
        for chunk in chunks
        if checkpoint_key(chunk.act_code, chunk.section_number) not in completed
    ]
    skipped = len(chunks) - len(pending)

    with psycopg.connect(database_url) as conn:
        for start in range(0, len(pending), batch_size):
            batch = pending[start : start + batch_size]
            vectors = embed_batch_with_backoff(
                embedder,
                [chunk.embedding_text for chunk in batch],
                max_retries=max_retries,
                base_delay=retry_base_delay,
                sleeper=sleeper,
            )
            _upsert_chunks(conn, batch, vectors)
            conn.commit()

            completed.update(
                checkpoint_key(chunk.act_code, chunk.section_number)
                for chunk in batch
            )
            if checkpoint_file is not None:
                save_checkpoint(checkpoint_file, completed)

        _upsert_crosswalk(conn, crosswalks)
        conn.commit()

    logger.info(
        "ingestion_completed",
        extra={
            "statutes": len(statutes),
            "chunks": len(chunks),
            "crosswalks": len(crosswalks),
            "skipped": skipped,
            "law_pack": law_pack,
        },
    )
    return IngestionSummary(
        statutes=len(statutes),
        chunks=len(chunks),
        crosswalks=len(crosswalks),
        skipped=skipped,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest verified NyayaSetu statute corpora")
    parser.add_argument("--seed-dir", type=Path, default=None)
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=None,
        help="Parsed JSON corpus directory (takes precedence over --seed-dir)",
    )
    parser.add_argument("--database-url", default=None)
    parser.add_argument(
        "--embedder",
        choices=["local", "gemini", "openai"],
        default=None,
        help="Override EMBEDDINGS_PROVIDER (local is offline-only)",
    )
    parser.add_argument("--law-pack", default=None)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument(
        "--checkpoint-file",
        type=Path,
        default=None,
        help="Resume checkpoint (defaults to .ingestion_checkpoint.json "
        "when --source-dir is used)",
    )
    parser.add_argument("--max-retries", type=int, default=5)
    parser.add_argument("--retry-base-delay", type=float, default=1.0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")

    corpus_dir = args.source_dir or args.seed_dir or DEFAULT_SEED_DIR

    if args.dry_run:
        statutes, crosswalks = load_seed_data(corpus_dir)
        if args.law_pack is not None:
            statutes = [
                item for item in statutes if item.law_pack == args.law_pack
            ]
            act_codes = {item.act_code for item in statutes}
            crosswalks = [
                item for item in crosswalks if item.new_act_code in act_codes
            ]
        chunks = build_chunks(statutes)
        print(
            f"DRY RUN: {len(statutes)} statute records, {len(chunks)} chunks, "
            f"{len(crosswalks)} crosswalk rows, no database writes"
        )
        return 0

    settings = get_settings()
    database_url = args.database_url
    if database_url is None and settings.database_url is not None:
        database_url = settings.database_url.get_secret_value()
    if not database_url:
        parser.error("--database-url or DATABASE_URL is required")

    checkpoint_file = args.checkpoint_file
    if checkpoint_file is None and args.source_dir is not None:
        checkpoint_file = Path(".ingestion_checkpoint.json")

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
            corpus_dir,
            database_url,
            embedder,
            batch_size=args.batch_size,
            law_pack=args.law_pack,
            checkpoint_file=checkpoint_file,
            max_retries=args.max_retries,
            retry_base_delay=args.retry_base_delay,
        )
    finally:
        embedder.close()

    print(
        f"INGESTED: {summary.statutes} statutes, {summary.chunks} chunks, "
        f"{summary.crosswalks} crosswalk rows, {summary.skipped} checkpointed"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
