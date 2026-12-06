import json
from pathlib import Path
from typing import Any

from ingestion.corpus_validator import (
    iter_payload_records,
    validate_corpus_files,
    validate_records,
)


def _record(**overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "act_code": "BNS_2023",
        "act_name": "The Bharatiya Nyaya Sanhita, 2023",
        "section_number": "318",
        "heading": "Cheating",
        "content": (
            "(1) Whoever, by deceiving any person, fraudulently induces that "
            "person to deliver property commits cheating."
        ),
        "status": "ACTIVE",
        "law_pack": "CORE_CRIMINAL",
        "metadata": {"retrieval_unit": "SECTION"},
    }
    record.update(overrides)
    return record


def _codes(report: Any) -> set[str]:
    return {issue.code for issue in report.issues}


def test_valid_corpus_with_resolving_crosswalk_passes() -> None:
    report = validate_records(
        [_record(), _record(section_number="319", heading="Cheating by personation")],
        [
            {
                "old_act_code": "IPC_1860",
                "old_section": "420",
                "new_act_code": "BNS_2023",
                "new_section": "318",
            }
        ],
    )

    assert report.ok
    assert report.statutes == 2
    assert report.crosswalks == 1


def test_duplicate_section_keys_are_reported() -> None:
    report = validate_records([_record(), _record()])

    assert not report.ok
    assert "DUPLICATE_SECTION" in _codes(report)


def test_empty_truncated_and_dangling_text_is_reported() -> None:
    report = validate_records(
        [
            _record(section_number="1", content=""),
            _record(section_number="2", content="Short."),
            _record(
                section_number="3",
                content="The procedure established by the Code of Criminal and",
            ),
        ]
    )
    codes = _codes(report)

    assert "EMPTY_CONTENT" in codes
    assert "TRUNCATED_CONTENT" in codes
    truncated = [issue for issue in report.issues if issue.code == "TRUNCATED_CONTENT"]
    assert len(truncated) >= 2


def test_explicitly_omitted_sections_may_be_short() -> None:
    report = validate_records(
        [_record(section_number="5", content="[Omitted.]", status="REPEALED")]
    )

    assert report.ok


def test_missing_fields_invalid_metadata_and_status_are_reported() -> None:
    incomplete = _record()
    del incomplete["heading"]
    del incomplete["law_pack"]

    report = validate_records(
        [
            incomplete,
            _record(
                section_number="319",
                metadata=["not", "an", "object"],
                status="DRAFT",
            ),
        ]
    )
    codes = _codes(report)

    assert "MISSING_FIELD" in codes
    assert "INVALID_METADATA" in codes
    assert "INVALID_STATUS" in codes


def test_dangling_crosswalk_target_is_reported() -> None:
    report = validate_records(
        [_record()],
        [
            {
                "old_act_code": "IPC_1860",
                "old_section": "420",
                "new_act_code": "BNS_2023",
                "new_section": "9999",
            }
        ],
    )

    assert "DANGLING_CROSSWALK_TARGET" in _codes(report)


def test_validator_reads_both_seed_payload_shapes() -> None:
    direct = _record(section_number="1")
    nested = _record(section_number="2")

    assert iter_payload_records({"records": [direct]}) == [direct]
    assert iter_payload_records({"acts": [{"records": [nested]}]}) == [nested]
    assert iter_payload_records(["not", "a", "payload"]) == []


def test_corpus_files_are_loaded_and_validated(tmp_path: Path) -> None:
    (tmp_path / "bns_2023.json").write_text(
        json.dumps(
            {
                "source_format": "official_pdf_v1",
                "act_code": "BNS_2023",
                "records": [_record()],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "crosswalk.json").write_text(
        json.dumps(
            {
                "records": [
                    {
                        "old_act_code": "IPC_1860",
                        "old_section": "420",
                        "new_act_code": "BNS_2023",
                        "new_section": "318",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    report = validate_corpus_files(
        [tmp_path / "bns_2023.json"],
        [tmp_path / "crosswalk.json"],
    )

    assert report.ok
    assert report.statutes == 1
    assert report.crosswalks == 1
