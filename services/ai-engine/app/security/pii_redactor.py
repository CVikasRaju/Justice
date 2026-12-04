"""DPDP-compliant PII redaction.

Raw identifiers never leave the process. A redacted payload is sent to the LLM,
and the mapping from placeholder back to the original value exists only in the
short-lived request session used to re-hydrate the authenticated user's draft.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_ENTITY_PRIORITY = {
    "AADHAAR": 0,
    "PAN": 1,
    "EMAIL": 2,
    "PHONE": 3,
    "IFSC": 4,
    "BANK_ACCOUNT": 5,
    "ADDRESS": 6,
    "PERSON": 7,
}

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "AADHAAR",
        re.compile(
            r"(?i)\b(?:aadhaar|uid)\s*(?:number|no\.?)?\s*[:\-]?\s*"
            r"(?:\d{4}\s?\d{4}\s?\d{4}|\d{12})"
            r"|\b\d{4}\s\d{4}\s\d{4}\b"
        ),
    ),
    ("PAN", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")),
    (
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    ),
    ("PHONE", re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")),
    ("IFSC", re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")),
    ("BANK_ACCOUNT", re.compile(r"(?<!\d)\d{9,18}(?!\d)")),
    (
        "ADDRESS",
        re.compile(
            r"(?im)^\s*(?:address|residential address|r/o|resident of)"
            r"\s*[:\-]?\s*(.+)$"
        ),
    ),
    (
        "PERSON",
        re.compile(
            r"\b(?:Shri|Shree|Smt|Kum|Dr|Mr|Mrs|Ms)\.?\s+"
            r"[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,3}\b"
        ),
    ),
)


@dataclass(frozen=True)
class RedactionResult:
    redacted_text: str
    mapping: dict[str, str] = field(default_factory=dict)

    def rehydrate(self, text: str) -> str:
        restored = text
        for token, original in self.mapping.items():
            restored = restored.replace(token, original)
        return restored


class PIIRedactor:
    """Detect Indian identifiers and replace them with stable session tokens."""

    @staticmethod
    def _selected_spans(
        text: str,
    ) -> list[tuple[int, int, str, str]]:
        candidates: list[tuple[int, int, str, str]] = []
        for entity_type, pattern in _PATTERNS:
            for match in pattern.finditer(text):
                candidates.append(
                    (match.start(), match.end(), entity_type, match.group(0))
                )

        candidates.sort(key=lambda item: (item[0], _ENTITY_PRIORITY[item[2]]))
        selected: list[tuple[int, int, str, str]] = []
        last_end = -1
        for candidate in candidates:
            if candidate[0] < last_end:
                continue
            selected.append(candidate)
            last_end = candidate[1]
        return selected

    def redact(self, text: str) -> RedactionResult:
        parts: list[str] = []
        mapping: dict[str, str] = {}
        counts: dict[str, int] = {}
        cursor = 0
        for start, end, entity_type, value in self._selected_spans(text):
            parts.append(text[cursor:start])
            counts[entity_type] = counts.get(entity_type, 0) + 1
            token = f"[{entity_type}_{counts[entity_type]}]"
            mapping[token] = value
            parts.append(token)
            cursor = end
        parts.append(text[cursor:])
        return RedactionResult(redacted_text="".join(parts), mapping=mapping)

    def redact_many(self, texts: list[str]) -> list[RedactionResult]:
        """Redact several texts with one shared, collision-free token space."""

        counts: dict[str, int] = {}
        results: list[RedactionResult] = []
        for text in texts:
            parts: list[str] = []
            mapping: dict[str, str] = {}
            cursor = 0
            for start, end, entity_type, value in self._selected_spans(text):
                parts.append(text[cursor:start])
                counts[entity_type] = counts.get(entity_type, 0) + 1
                token = f"[{entity_type}_{counts[entity_type]}]"
                mapping[token] = value
                parts.append(token)
                cursor = end
            parts.append(text[cursor:])
            results.append(
                RedactionResult(redacted_text="".join(parts), mapping=mapping)
            )
        return results

    @staticmethod
    def rehydrate(text: str, mapping: dict[str, str]) -> str:
        restored = text
        for token, original in mapping.items():
            restored = restored.replace(token, original)
        return restored
