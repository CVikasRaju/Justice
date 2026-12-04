from collections.abc import Sequence

from rag.repository import PostgresStatuteRepository, StatuteRecord
from rag.verifier import CitationVerifier


def _record(
    *,
    record_id: int,
    act_code: str,
    section_number: str,
    heading: str,
    content: str,
) -> StatuteRecord:
    return StatuteRecord(
        id=record_id,
        law_pack="CORE_CRIMINAL" if act_code != "CONSTITUTION_INDIA" else "CONSTITUTION",
        act_code=act_code,
        act_name=act_code,
        section_number=section_number,
        heading=heading,
        content=content,
        status="ACTIVE",
        metadata={},
    )


class FakeLookup:
    def __init__(self, records: Sequence[StatuteRecord]) -> None:
        self._records = {(record.act_code, record.section_number): record for record in records}

    def get_statute(self, act_code: str, section_number: str) -> StatuteRecord | None:
        return self._records.get((act_code, section_number))


def _lookup() -> FakeLookup:
    return FakeLookup(
        [
            _record(
                record_id=1,
                act_code="BNS_2023",
                section_number="318",
                heading="Cheating",
                content="(1) Whoever cheats shall be punished...",
            ),
            _record(
                record_id=2,
                act_code="BNSS_2023",
                section_number="105",
                heading="Recording of search and seizure",
                content="The process of conducting search shall be recorded...",
            ),
            _record(
                record_id=3,
                act_code="CONSTITUTION_INDIA",
                section_number="22",
                heading="Protection against arrest",
                content="(1) No person who is arrested shall be detained...",
            ),
        ]
    )


def test_valid_citations_are_one_hundred_percent_verified():
    verifier = CitationVerifier(_lookup())
    result = verifier.verify(
        [
            {"act_code": "BNS", "section_number": "318"},
            {"act_code": "BNSS", "section_number": "105"},
            {"act_code": "Article", "section_number": "22"},
        ]
    )

    assert len(result.verified) == 3
    assert result.unverified == []
    assert result.citation_verification_passed is True
    assert result.requires_regeneration is False
    assert any("Whoever cheats" in citation.canonical_text for citation in result.verified)


def test_fake_citations_are_one_hundred_percent_rejected():
    verifier = CitationVerifier(_lookup())
    result = verifier.verify(
        [
            {"act_code": "BNS", "section_number": "9999"},
            {"act_code": "Article", "section_number": "550"},
        ]
    )

    assert result.verified == []
    assert len(result.unverified) == 2
    assert result.citation_verification_passed is False
    assert result.requires_regeneration is True
    assert {item.reason for item in result.unverified} == {"not_found_in_statute_chunks"}


def test_subsection_citation_resolves_to_base_section():
    verifier = CitationVerifier(_lookup())
    result = verifier.verify([{"act_code": "BNS", "section_number": "318(4)"}])

    assert len(result.verified) == 1
    assert result.verified[0].section_number == "318"
    assert result.verified[0].cited_subsection == "(4)"


def test_unknown_act_is_not_guessed():
    verifier = CitationVerifier(_lookup())
    result = verifier.verify([{"act_code": "Imaginary Act", "section_number": "1"}])

    assert result.verified == []
    assert result.unverified[0].reason == "unrecognized_act_or_section"


def test_sanitized_output_strips_fake_citations_and_flags_regeneration():
    verifier = CitationVerifier(_lookup())
    sanitized, result = verifier.sanitize_structured_output(
        {
            "answer": "The provision applies.",
            "citations": [
                {"act_code": "BNS", "section_number": "318"},
                {"act_code": "BNS", "section_number": "9999"},
            ],
        }
    )

    assert len(sanitized["citations"]) == 1
    assert sanitized["citations"][0]["section_number"] == "318"
    assert sanitized["citation_verification_passed"] is False
    assert sanitized["unverified_citations_removed"] == 1
    assert sanitized["requires_regeneration"] is True
    assert result.unverified[0].raw["section_number"] == "9999"


def test_database_verifier_accepts_real_corpus_and_rejects_fake(seeded_database):
    repository = PostgresStatuteRepository(seeded_database)
    try:
        verifier = CitationVerifier(repository)
        valid = verifier.verify(
            [
                {"act_code": "BNS", "section_number": "318"},
                {"act_code": "BNSS", "section_number": "105"},
                {"act_code": "Constitution", "section_number": "22"},
            ]
        )
        fake = verifier.verify([{"act_code": "BNS", "section_number": "9999"}])
    finally:
        repository.close()

    assert len(valid.verified) == 3
    assert valid.unverified == []
    assert fake.verified == []
    assert len(fake.unverified) == 1
