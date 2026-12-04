"""Hierarchy-aware statute chunking.

A chunk is one canonical Section or Article. The full statutory content is
kept intact so provisos, explanations and illustrations never get separated
from the provision they qualify. The parser also stores the hierarchy in
JSONB metadata for citation display and future sub-section retrieval.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

SUBSECTION_RE = re.compile(r"\((\d{1,2})\)")
PROVISO_RE = re.compile(
    r"(Provided(?: further)? that\b.*?)"
    r"(?=(?:Provided(?: further)? that\b)|(?:Explanation(?:\s+[IVX]+)?\.—)|$)",
    re.DOTALL,
)
EXPLANATION_RE = re.compile(
    r"(Explanation(?:\s+[IVX]+)?\.—.*?)"
    r"(?=(?:Explanation(?:\s+[IVX]+)?\.—)|$)",
    re.DOTALL,
)
WORD_RE = re.compile(r"\S+")
_REFERENCE_PREFIX_RE = re.compile(r"(?i)\b(?:sub-?section|section|clause|article|rule)\s*$")


@dataclass(frozen=True)
class StatuteSeedRecord:
    """A bare-Act section as loaded from the verified seed datasets."""

    act_code: str
    act_name: str
    section_number: str
    heading: str
    content: str
    status: str
    law_pack: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class StatuteChunk:
    """A persisted retrieval unit plus its optional embedding."""

    law_pack: str
    act_code: str
    act_name: str
    section_number: str
    heading: str
    content: str
    status: str
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding: list[float] | None = None

    @property
    def embedding_text(self) -> str:
        """Text sent to the embedding provider; heading is weighted by repetition."""

        return (
            f"{self.act_code} {self.section_number} "
            f"{self.heading} {self.heading} {self.heading} {self.content}"
        )


def _depth_before(content: str) -> list[int]:
    """Return parenthesis depth immediately before each character index."""

    depths: list[int] = []
    depth = 0
    for char in content:
        depths.append(depth)
        if char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
    depths.append(depth)
    return depths


def _is_reference_marker(content: str, start: int) -> bool:
    """Reject inline references such as `sub-section (6)` or `clause (1)`."""

    prefix = content[:start].rstrip()
    if not prefix:
        return False
    if _REFERENCE_PREFIX_RE.search(prefix):
        return True
    return prefix[-1] not in ".;:\n—)]"


def _top_level_subsections(content: str) -> list[dict[str, str]]:
    """Split only on `(1)`, `(2)` markers that begin a real sub-section."""

    depths = _depth_before(content)
    matches = [
        match
        for match in SUBSECTION_RE.finditer(content)
        if depths[match.start()] == 0 and not _is_reference_marker(content, match.start())
    ]
    parts: list[dict[str, str]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        parts.append(
            {
                "label": match.group(1),
                "text": content[match.start() : end].strip(),
            }
        )
    return parts


def build_chunk(record: StatuteSeedRecord) -> StatuteChunk:
    """Build one canonical chunk with hierarchy metadata and no truncation."""

    subsections = _top_level_subsections(record.content)
    provisos = [match.group(1).strip() for match in PROVISO_RE.finditer(record.content)]
    explanations = [match.group(1).strip() for match in EXPLANATION_RE.finditer(record.content)]
    token_estimate = len(WORD_RE.findall(record.content))

    metadata: dict[str, Any] = dict(record.metadata)
    metadata["hierarchy"] = {
        "subsections": subsections,
        "provisos": provisos,
        "explanations": explanations,
    }
    metadata["token_estimate"] = token_estimate
    metadata["is_long_section"] = token_estimate > 800
    metadata["retrieval_unit"] = "SECTION"

    return StatuteChunk(
        law_pack=record.law_pack,
        act_code=record.act_code,
        act_name=record.act_name,
        section_number=record.section_number,
        heading=record.heading,
        content=record.content,
        status=record.status,
        metadata=metadata,
    )


def build_chunks(records: list[StatuteSeedRecord]) -> list[StatuteChunk]:
    """Build canonical chunks for an entire seed batch."""

    return [build_chunk(record) for record in records]
