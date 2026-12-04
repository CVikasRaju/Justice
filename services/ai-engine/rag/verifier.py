"""Deterministic citation verification.

Every citation must resolve to a row in `statute_chunks`. Anything that does
not resolve is stripped before a response reaches the user and counted for
server-side telemetry. No model is used to judge whether a citation is real.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from rag.normalization import normalize_act_code, normalize_section_number
from rag.repository import StatuteRecord

logger = logging.getLogger(__name__)

_SUBSECTION_SUFFIX_RE = re.compile(r"\(\d{1,3}\)$")


class StatuteLookup(Protocol):
    def get_statute(self, act_code: str, section_number: str) -> StatuteRecord | None: ...


@dataclass(frozen=True)
class VerifiedCitation:
    act_code: str
    section_number: str
    heading: str
    canonical_text: str
    status: str
    quote_snippet: str | None = None
    cited_subsection: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "act_code": self.act_code,
            "section_number": self.section_number,
            "heading": self.heading,
            "canonical_text": self.canonical_text,
            "status": self.status,
            "quote_snippet": self.quote_snippet,
            "cited_subsection": self.cited_subsection,
        }


@dataclass(frozen=True)
class UnverifiedCitation:
    act_code: str | None
    section_number: str | None
    raw: dict[str, Any] = field(default_factory=dict)
    reason: str = "not_found"


@dataclass(frozen=True)
class VerificationResult:
    verified: list[VerifiedCitation] = field(default_factory=list)
    unverified: list[UnverifiedCitation] = field(default_factory=list)

    @property
    def citation_verification_passed(self) -> bool:
        return not self.unverified

    @property
    def requires_regeneration(self) -> bool:
        return bool(self.unverified)


class CitationVerifier:
    """Resolve citation keys against the canonical statute corpus."""

    def __init__(self, lookup: StatuteLookup) -> None:
        self._lookup = lookup

    def verify(self, citations: Sequence[Mapping[str, Any]]) -> VerificationResult:
        verified: list[VerifiedCitation] = []
        unverified: list[UnverifiedCitation] = []

        for raw in citations:
            act_raw = raw.get("act_code") or raw.get("act") or raw.get("act_name")
            section_raw = (
                raw.get("section_number") or raw.get("section") or raw.get("article")
            )
            act_code = normalize_act_code(str(act_raw)) if act_raw else None
            section_number = normalize_section_number(section_raw)

            if act_code is None or section_number is None:
                unverified.append(
                    UnverifiedCitation(
                        act_code=act_code,
                        section_number=section_number,
                        raw=dict(raw),
                        reason="unrecognized_act_or_section",
                    )
                )
                continue

            record = self._lookup.get_statute(act_code, section_number)
            cited_subsection: str | None = None
            if record is None:
                base_section = _SUBSECTION_SUFFIX_RE.sub("", section_number)
                if base_section != section_number:
                    record = self._lookup.get_statute(act_code, base_section)
                    if record is not None:
                        cited_subsection = section_number[len(base_section) :]

            if record is None:
                unverified.append(
                    UnverifiedCitation(
                        act_code=act_code,
                        section_number=section_number,
                        raw=dict(raw),
                        reason="not_found_in_statute_chunks",
                    )
                )
                continue

            quote = raw.get("quote_snippet")
            verified.append(
                VerifiedCitation(
                    act_code=record.act_code,
                    section_number=record.section_number,
                    heading=record.heading,
                    canonical_text=record.content,
                    status=record.status,
                    quote_snippet=str(quote) if quote is not None else None,
                    cited_subsection=cited_subsection,
                )
            )

        logger.info(
            "citation_verification",
            extra={
                "verified_count": len(verified),
                "unverified_count": len(unverified),
                "requires_regeneration": bool(unverified),
            },
        )
        return VerificationResult(verified=verified, unverified=unverified)

    def sanitize_structured_output(
        self,
        output: Mapping[str, Any],
    ) -> tuple[dict[str, Any], VerificationResult]:
        """Replace model citations with verified canonical citations only."""

        raw_citations = output.get("citations")
        citations = (
            [item for item in raw_citations if isinstance(item, Mapping)]
            if isinstance(raw_citations, list)
            else []
        )
        result = self.verify(citations)

        sanitized = dict(output)
        sanitized["citations"] = [citation.to_dict() for citation in result.verified]
        sanitized["verified_citations"] = [
            citation.to_dict() for citation in result.verified
        ]
        sanitized["citation_verification_passed"] = result.citation_verification_passed
        sanitized["unverified_citations_removed"] = len(result.unverified)
        sanitized["requires_regeneration"] = result.requires_regeneration
        return sanitized, result
