"""PostgreSQL access for statute lookup, hybrid search and crosswalk expansion."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import psycopg
from psycopg.rows import dict_row


@dataclass(frozen=True)
class StatuteRecord:
    id: int
    law_pack: str
    act_code: str
    act_name: str
    section_number: str
    heading: str
    content: str
    status: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class CrosswalkRecord:
    old_act_code: str
    old_section: str
    new_act_code: str
    new_section: str
    change_summary: str
    punishment_delta: str | None = None
    procedural_delta: str | None = None


@dataclass
class HybridHit:
    id: int
    law_pack: str
    act_code: str
    act_name: str
    section_number: str
    heading: str
    content: str
    status: str
    metadata: dict[str, Any]
    score: float
    fts_rank: int
    vector_rank: int
    exact_match: bool
    crosswalk: tuple[CrosswalkRecord, ...] = field(default_factory=tuple)


def vector_literal(values: Sequence[float]) -> str:
    """Format a vector for a parameterised `%s::vector` cast."""

    return "[" + ",".join(f"{float(value):.8f}" for value in values) + "]"


def _to_statute(row: dict[str, Any]) -> StatuteRecord:
    return StatuteRecord(
        id=int(row["id"]),
        law_pack=str(row["law_pack"]),
        act_code=str(row["act_code"]),
        act_name=str(row["act_name"]),
        section_number=str(row["section_number"]),
        heading=str(row["heading"]),
        content=str(row["content"]),
        status=str(row["status"]),
        metadata=dict(row["metadata"] or {}),
    )


def _to_crosswalk(row: dict[str, Any]) -> CrosswalkRecord:
    return CrosswalkRecord(
        old_act_code=str(row["old_act_code"]),
        old_section=str(row["old_section"]),
        new_act_code=str(row["new_act_code"]),
        new_section=str(row["new_section"]),
        change_summary=str(row["change_summary"]),
        punishment_delta=str(row["punishment_delta"]) if row["punishment_delta"] else None,
        procedural_delta=str(row["procedural_delta"]) if row["procedural_delta"] else None,
    )


def _to_hit(row: dict[str, Any]) -> HybridHit:
    return HybridHit(
        id=int(row["id"]),
        law_pack=str(row["law_pack"]),
        act_code=str(row["act_code"]),
        act_name=str(row["act_name"]),
        section_number=str(row["section_number"]),
        heading=str(row["heading"]),
        content=str(row["content"]),
        status=str(row["status"]),
        metadata=dict(row["metadata"] or {}),
        score=float(row["score"]),
        fts_rank=int(row["fts_rank"]),
        vector_rank=int(row["vector_rank"]),
        exact_match=bool(row["exact_match"]),
    )


class PostgresStatuteRepository:
    """Small synchronous repository used by ingestion, retrieval and verification."""

    def __init__(self, dsn: str) -> None:
        self._conn: psycopg.Connection[Any] = psycopg.connect(
            dsn,
            autocommit=True,
            row_factory=dict_row,
            connect_timeout=15,
        )

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> PostgresStatuteRepository:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def get_statute(self, act_code: str, section_number: str) -> StatuteRecord | None:
        row = self._conn.execute(
            "SELECT id, law_pack, act_code, act_name, section_number, heading, "
            "content, status::text AS status, metadata "
            "FROM public.statute_chunks "
            "WHERE act_code = %s AND section_number = %s",
            (act_code, section_number),
        ).fetchone()
        return _to_statute(row) if row is not None else None

    def find_crosswalk(self, references: Sequence[tuple[str, str]]) -> list[CrosswalkRecord]:
        """Find mappings touching either the old or new side of a reference."""

        clauses: list[str] = []
        params: list[str] = []
        for act_code, section_number in references:
            clauses.append("(old_act_code = %s AND old_section = %s)")
            params.extend([act_code, section_number])
            clauses.append("(new_act_code = %s AND new_section = %s)")
            params.extend([act_code, section_number])
        if not clauses:
            return []
        rows = self._conn.execute(
            "SELECT old_act_code, old_section, new_act_code, new_section, "
            "change_summary, punishment_delta, procedural_delta "
            "FROM public.statutory_crosswalk WHERE "
            + " OR ".join(clauses)
            + " ORDER BY old_act_code, old_section, new_act_code, new_section",
            params,
        ).fetchall()
        return [_to_crosswalk(row) for row in rows]

    def search_hybrid(
        self,
        query_text: str,
        query_embedding: Sequence[float],
        limit: int = 10,
        law_packs: Sequence[str] | None = None,
    ) -> list[HybridHit]:
        """Call the RRF RPC with parameterised text, vector and law-pack filter."""

        if len(query_embedding) != 1536:
            raise ValueError("query_embedding must have 1536 dimensions")
        packs = list(law_packs) if law_packs is not None else None
        rows = self._conn.execute(
            "SELECT id, law_pack, act_code, act_name, section_number, heading, "
            "content, status::text AS status, metadata, score, fts_rank, "
            "vector_rank, exact_match "
            "FROM public.hybrid_statute_search(%s, %s::vector, %s, %s)",
            (query_text, vector_literal(query_embedding), limit, packs),
        ).fetchall()
        return [_to_hit(row) for row in rows]
