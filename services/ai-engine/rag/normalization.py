"""Canonical act and section normalization.

The LLM may cite an Act by its short name, full name, or old/new code.
These helpers map every accepted alias to the exact `act_code` stored in
`statute_chunks`, so verification is deterministic rather than fuzzy.
"""

from __future__ import annotations

import re

ACT_ALIASES: dict[str, str] = {
    "bns": "BNS_2023",
    "bns2023": "BNS_2023",
    "bharatiyanyayasanhita": "BNS_2023",
    "bnss": "BNSS_2023",
    "bnss2023": "BNSS_2023",
    "bharatiyanagriksurakshakanhita": "BNSS_2023",
    "bharatiyanagriksurakshasanhita": "BNSS_2023",
    "bharatiyasakshyaadhiniyam": "BSA_2023",
    "bsa": "BSA_2023",
    "bsa2023": "BSA_2023",
    "ipc": "IPC_1860",
    "ipc1860": "IPC_1860",
    "indianpenalcode": "IPC_1860",
    "crpc": "CRPC_1973",
    "crpc1973": "CRPC_1973",
    "codeofcriminalprocedure": "CRPC_1973",
    "iea": "IEA_1872",
    "iea1872": "IEA_1872",
    "indianevidenceact": "IEA_1872",
    "constitution": "CONSTITUTION_INDIA",
    "constitutionofindia": "CONSTITUTION_INDIA",
    "constitutionindia": "CONSTITUTION_INDIA",
    "article": "CONSTITUTION_INDIA",
}

_ACT_KEY_RE = re.compile(r"[^a-z0-9]")
_SECTION_PREFIX_RE = re.compile(r"(?i)\b(?:section|article|s|art)\.?\s*")
_SECTION_RE = re.compile(r"\d{1,5}[A-Za-z]?(?:\(\d{1,3}\))?")


def normalize_act_code(raw: str | None) -> str | None:
    """Return the canonical `act_code` for an alias, or None if unknown."""

    if raw is None:
        return None
    key = _ACT_KEY_RE.sub("", raw.lower())
    if not key:
        return None
    return ACT_ALIASES.get(key)


def normalize_section_number(raw: str | int | None) -> str | None:
    """Return a bare section/article number, preserving a sub-section suffix."""

    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    text = _SECTION_PREFIX_RE.sub("", text).strip()
    text = text.strip(" .,:;-")
    if not _SECTION_RE.fullmatch(text):
        return None
    return text
