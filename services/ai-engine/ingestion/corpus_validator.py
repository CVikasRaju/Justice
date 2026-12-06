"""Static audit of parsed statute corpora before database ingestion.

The validator is deliberately independent of the database and of any LLM. It
fails loudly on duplicate keys, missing or truncated text, invalid metadata and
crosswalk rows that point at sections absent from the corpus, because the
CitationVerifier can only cite what has actually been ingested.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = (
    "act_code",
    "act_name",
    "section_number",
    "heading",
    "content",
    "law_pack",
    "status",
)
VALID_STATUSES = frozenset({"ACTIVE", "REPEALED", "AMENDED"})
MIN_CONTENT_CHARS = 40
DANGLING_END_RE = re.compile(
    r"(?:^|\s)(?:the|and|or|of|to|in|by|with|a|an|section|article)\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class CorpusIssue:
    code: str
    location: str
    detail: str

    def render(self) -> str:
        return f"{self.code}  {self.location}: {self.detail}"


@dataclass(frozen=True)
class CorpusReport:
    statutes: int
    crosswalks: int
    issues: tuple[CorpusIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.issues


def iter_payload_records(payload: Any) -> list[dict[str, Any]]:
    """Accept both `{"records": [...]}` and `{"acts": [{"records": [...]}]}`."""

    if not isinstance(payload, dict):
        return []
    records: list[dict[str, Any]] = []
    direct = payload.get("records")
    if isinstance(direct, list):
        records.extend(item for item in direct if isinstance(item, dict))
    acts = payload.get("acts")
    if isinstance(acts, list):
        for act in acts:
            if isinstance(act, dict) and isinstance(act.get("records"), list):
                records.extend(
                    item for item in act["records"] if isinstance(item, dict)
                )
    return records


def load_corpus_documents(
    paths: Iterable[Path],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    statutes: list[dict[str, Any]] = []
    crosswalks: list[dict[str, Any]] = []
    for path in paths:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
        for record in iter_payload_records(payload):
            if "old_act_code" in record:
                crosswalks.append(record)
            else:
                statutes.append(record)
    return statutes, crosswalks


def _text(record: dict[str, Any], field: str) -> str:
    value = record.get(field)
    return value if isinstance(value, str) else ""


def _location(record: dict[str, Any], index: int) -> str:
    act = _text(record, "act_code") or f"record[{index}]"
    section = _text(record, "section_number") or "?"
    return f"{act}:{section}"


def validate_records(
    statutes: Sequence[dict[str, Any]],
    crosswalks: Sequence[dict[str, Any]] = (),
) -> CorpusReport:
    issues: list[CorpusIssue] = []
    keys: set[tuple[str, str]] = set()
    seen: set[tuple[str, str]] = set()

    for index, record in enumerate(statutes):
        location = _location(record, index)

        for field in REQUIRED_FIELDS:
            value = record.get(field)
            if not isinstance(value, str) or not value.strip():
                issues.append(
                    CorpusIssue(
                        code="MISSING_FIELD",
                        location=location,
                        detail=f"required field '{field}' is missing or empty",
                    )
                )

        metadata = record.get("metadata")
        if metadata is not None and not isinstance(metadata, dict):
            issues.append(
                CorpusIssue(
                    code="INVALID_METADATA",
                    location=location,
                    detail="'metadata' must be a JSON object",
                )
            )

        status = _text(record, "status")
        if status and status not in VALID_STATUSES:
            issues.append(
                CorpusIssue(
                    code="INVALID_STATUS",
                    location=location,
                    detail=f"'{status}' is not one of {sorted(VALID_STATUSES)}",
                )
            )

        act_code = _text(record, "act_code").strip()
        section_number = _text(record, "section_number").strip()
        if act_code and section_number:
            key = (act_code, section_number)
            if key in seen:
                issues.append(
                    CorpusIssue(
                        code="DUPLICATE_SECTION",
                        location=location,
                        detail="(act_code, section_number) appears more than once",
                    )
                )
            seen.add(key)
            keys.add(key)

        content = _text(record, "content").strip()
        omitted = "omitted" in content.lower()
        if not content:
            issues.append(
                CorpusIssue(
                    code="EMPTY_CONTENT",
                    location=location,
                    detail="section text is empty",
                )
            )
        elif not omitted and len(content) < MIN_CONTENT_CHARS:
            issues.append(
                CorpusIssue(
                    code="TRUNCATED_CONTENT",
                    location=location,
                    detail=(
                        f"section text is only {len(content)} characters; "
                        "possible parse truncation"
                    ),
                )
            )
        elif not omitted and DANGLING_END_RE.search(content):
            issues.append(
                CorpusIssue(
                    code="TRUNCATED_CONTENT",
                    location=location,
                    detail="section text ends on a dangling connector word",
                )
            )

    for row in crosswalks:
        location = (
            f"{_text(row, 'old_act_code') or '?'}:"
            f"{_text(row, 'old_section') or '?'}"
        )
        for field in (
            "old_act_code",
            "old_section",
            "new_act_code",
            "new_section",
        ):
            if not _text(row, field).strip():
                issues.append(
                    CorpusIssue(
                        code="MISSING_FIELD",
                        location=location,
                        detail=f"crosswalk field '{field}' is missing or empty",
                    )
                )
        target = (
            _text(row, "new_act_code").strip(),
            _text(row, "new_section").strip(),
        )
        if all(target) and target not in keys:
            issues.append(
                CorpusIssue(
                    code="DANGLING_CROSSWALK_TARGET",
                    location=location,
                    detail=(
                        f"target {target[0]}:{target[1]} is absent from the corpus"
                    ),
                )
            )

    return CorpusReport(
        statutes=len(statutes),
        crosswalks=len(crosswalks),
        issues=tuple(issues),
    )


def validate_corpus_files(
    corpus_paths: Iterable[Path],
    crosswalk_paths: Iterable[Path] = (),
) -> CorpusReport:
    statutes, embedded_crosswalks = load_corpus_documents(
        list(corpus_paths) + list(crosswalk_paths)
    )
    return validate_records(statutes, embedded_crosswalks)
