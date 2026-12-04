"""Hybrid retrieval with automatic IPC/CrPC/IEA -> BNS/BNSS/BSA expansion."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from ingestion.embeddings import EmbeddingProvider
from rag.normalization import normalize_act_code, normalize_section_number
from rag.repository import CrosswalkRecord, HybridHit, PostgresStatuteRepository

ACT_PATTERN = r"IPC|CrPC|Cr\.P\.C\.|IEA|BNS|BNSS|BSA|Constitution"

ACT_FIRST_RE = re.compile(
    rf"\b(?P<act>{ACT_PATTERN})\s*(?:Section|Article|s\.?|art\.?)?\s*"
    r"(?P<number>\d{1,4}[A-Za-z]?)\b",
    re.IGNORECASE,
)
NUMBER_FIRST_RE = re.compile(
    rf"\b(?:Section|Article)\s*(?P<number>\d{{1,4}}[A-Za-z]?)\s*"
    rf"(?:of\s+)?(?P<act>{ACT_PATTERN})\b",
    re.IGNORECASE,
)
ARTICLE_ONLY_RE = re.compile(r"\bArticle\s+(?P<number>\d{1,4})\b", re.IGNORECASE)

# Grammar words are removed before coverage reranking; legal terms stay.
QUERY_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "by",
        "for",
        "from",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "were",
        "with",
        "without",
    }
)

COVERAGE_WEIGHT = 0.02

# Product-level query hints for named Indian legal concepts whose section
# heading does not contain the user's words. This is not a citation guess: it
# adds a retrieval term, and the verifier still validates the cited row.
LEGAL_QUERY_HINTS: tuple[tuple[re.Pattern[str], tuple[str, str]], ...] = (
    (
        re.compile(r"\b(?:zero\s+fir|another\s+district|different\s+district)\b", re.I),
        ("BNSS_2023", "173"),
    ),
    (
        re.compile(r"\b(?:audio[- ]?video|video\s+recording)\b", re.I),
        ("BNSS_2023", "105"),
    ),
)


@dataclass(frozen=True)
class StatuteReference:
    act_code: str | None
    section_number: str
    raw: str


def _query_terms(query: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", query.lower())
        if len(token) > 1 and token not in QUERY_STOPWORDS
    }


def _coverage(query: str, hit: HybridHit) -> float:
    """Fraction of meaningful query terms present in the retrieved section."""

    terms = _query_terms(query)
    if not terms:
        return 0.0
    haystack = f"{hit.act_code} {hit.heading} {hit.content}".lower()
    matched = sum(1 for term in terms if term in haystack)
    return matched / len(terms)


def _plausible_section(number: str) -> bool:
    """Reject years such as `BNS 2023` while keeping sections/articles."""

    digits = re.sub(r"\D", "", number)
    return bool(digits) and 1 <= int(digits) <= 600


def parse_references(query: str) -> list[StatuteReference]:
    """Extract explicit section/article references from a natural-language query."""

    found: dict[tuple[str | None, str], StatuteReference] = {}

    for regex in (ACT_FIRST_RE, NUMBER_FIRST_RE):
        for match in regex.finditer(query):
            raw_act = match.group("act")
            act_code = normalize_act_code(raw_act)
            if act_code is None:
                continue
            number = match.group("number")
            if not _plausible_section(number):
                continue
            section = normalize_section_number(number)
            if section is None:
                continue
            found[(act_code, section)] = StatuteReference(act_code, section, match.group(0).strip())

    for match in ARTICLE_ONLY_RE.finditer(query):
        number = match.group("number")
        if not _plausible_section(number):
            continue
        section = normalize_section_number(number)
        if section is not None:
            act_code = normalize_act_code("Constitution")
            if act_code is not None:
                found[(act_code, section)] = StatuteReference(
                    act_code, section, match.group(0).strip()
                )

    return list(found.values())


class Retriever:
    """Hybrid retriever that expands old-Act references through the crosswalk."""

    def __init__(
        self,
        repository: PostgresStatuteRepository,
        embedder: EmbeddingProvider,
    ) -> None:
        self._repository = repository
        self._embedder = embedder

    @staticmethod
    def _expanded_query(
        query: str,
        mappings: list[CrosswalkRecord],
    ) -> str:
        terms = [query]
        for pattern, (act_code, section) in LEGAL_QUERY_HINTS:
            if pattern.search(query):
                terms.append(f"{act_code.replace('_', ' ')} Section {section}")
        for mapping in mappings:
            for act_code, section in (
                (mapping.new_act_code, mapping.new_section),
                (mapping.old_act_code, mapping.old_section),
            ):
                terms.append(f"{act_code.replace('_', ' ')} Section {section}")
        return " ".join(terms)

    def retrieve(
        self,
        query: str,
        limit: int = 10,
        law_packs: list[str] | None = None,
    ) -> list[HybridHit]:
        refs = parse_references(query)
        mappings = self._repository.find_crosswalk(
            [(ref.act_code, ref.section_number) for ref in refs if ref.act_code is not None]
        )

        expanded = self._expanded_query(query, mappings)
        embedding = self._embedder.embed_query(expanded)
        hits = self._repository.search_hybrid(
            expanded,
            embedding,
            limit=max(limit * 2, 12),
            law_packs=law_packs,
        )

        by_key: dict[tuple[str, str], HybridHit] = {}
        for hit in hits:
            key = (hit.act_code, hit.section_number)
            existing = by_key.get(key)
            if existing is None or hit.score > existing.score:
                by_key[key] = hit

        # Crosswalk expansion is explicit, so a mapped active section is never
        # lost if the lexical part of the query only contains the old citation.
        for mapping in mappings:
            for act_code, section in (
                (mapping.new_act_code, mapping.new_section),
                (mapping.old_act_code, mapping.old_section),
            ):
                key = (act_code, section)
                if key in by_key:
                    continue
                record = self._repository.get_statute(act_code, section)
                if record is None:
                    continue
                if law_packs is not None and record.law_pack not in law_packs:
                    continue
                by_key[key] = HybridHit(
                    id=record.id,
                    law_pack=record.law_pack,
                    act_code=record.act_code,
                    act_name=record.act_name,
                    section_number=record.section_number,
                    heading=record.heading,
                    content=record.content,
                    status=record.status,
                    metadata=record.metadata,
                    score=1.0,
                    fts_rank=0,
                    vector_rank=0,
                    exact_match=True,
                )

        crosswalk = self._repository.find_crosswalk(list(by_key))
        for key, hit in by_key.items():
            hit.crosswalk = tuple(
                item
                for item in crosswalk
                if (item.old_act_code, item.old_section) == key
                or (item.new_act_code, item.new_section) == key
            )

        # RRF favours long definition sections that repeat common terms. A
        # small coverage rerank rewards the section that actually contains the
        # specific query concepts, without replacing the exact-section boost.
        ordered = sorted(
            by_key.values(),
            key=lambda hit: (
                -(hit.score + COVERAGE_WEIGHT * _coverage(query, hit)),
                hit.act_code,
                hit.section_number,
            ),
        )
        return ordered[:limit]


def hit_to_dict(hit: HybridHit) -> dict[str, Any]:
    """Serialize a hit without leaking internal database identifiers."""

    return {
        "act_code": hit.act_code,
        "act_name": hit.act_name,
        "section_number": hit.section_number,
        "heading": hit.heading,
        "content": hit.content,
        "status": hit.status,
        "score": round(hit.score, 6),
        "exact_match": hit.exact_match,
        "crosswalk": [
            {
                "old_act_code": item.old_act_code,
                "old_section": item.old_section,
                "new_act_code": item.new_act_code,
                "new_section": item.new_section,
                "change_summary": item.change_summary,
                "punishment_delta": item.punishment_delta,
                "procedural_delta": item.procedural_delta,
            }
            for item in hit.crosswalk
        ],
    }
