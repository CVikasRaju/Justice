import json
from pathlib import Path

import fitz
import pytest

from ingestion.pdf_parser import (
    parse_corpus,
    parse_pdf,
    resolve_source,
    write_corpus_json,
)


def _write_pdf(path: Path, pages: list[list[str]]) -> Path:
    document = fitz.open()
    for lines in pages:
        page = document.new_page(width=595, height=842)
        y = 50.0
        for line in lines:
            page.insert_text((40, y), line, fontsize=8)
            y += 12
    document.save(path)
    document.close()
    return path


def _act_pdf(tmp_path: Path) -> Path:
    return _write_pdf(
        tmp_path / "bharatiya_nyaya_sanhita_2023.pdf",
        [
            [
                "THE GAZETTE OF INDIA EXTRAORDINARY",
                "THE BHARATIYA NYAYA SANHITA, 2023",
                "CHAPTER I",
                "PRELIMINARY",
                (
                    "1. Short title, extent and commencement.—(1) This Act may "
                    "be called the Bharatiya Nyaya Sanhita, 2023."
                ),
                "(2) It extends to the whole of India.",
                (
                    "Provided that nothing in this section applies to Jammu "
                    "and Kashmir."
                ),
                "12. Substituted by Act 2 of 2024.",
                "Page 1",
            ],
            [
                "THE GAZETTE OF INDIA EXTRAORDINARY",
                (
                    "318. Cheating.—(1) Whoever, by deceiving any person, "
                    "fraudulently induces that person to deliver property."
                ),
                (
                    "Explanation.—It is immaterial whether the deception was "
                    "the sole cause."
                ),
                (
                    "(2) Whoever cheats shall be punished with imprisonment of "
                    "either description."
                ),
                "Page 2",
            ],
            [
                "THE GAZETTE OF INDIA EXTRAORDINARY",
                (
                    "319. Cheating by personation.—(1) A person is said to "
                    "cheat by personation if that person pretends to be some "
                    "other person."
                ),
                "Page 3",
            ],
        ],
    )


def test_multi_page_act_pdf_is_cleaned_and_split_by_section(tmp_path: Path) -> None:
    records = parse_pdf(_act_pdf(tmp_path))
    by_number = {record.section_number: record for record in records}

    assert list(by_number) == ["1", "318", "319"]
    assert by_number["318"].heading == "Cheating"
    assert by_number["318"].act_code == "BNS_2023"
    assert by_number["318"].law_pack == "CORE_CRIMINAL"
    assert by_number["318"].metadata["page_start"] == 2

    section_one = by_number["1"]
    assert "(1) This Act may be called" in section_one.content
    assert "(2) It extends to the whole of India." in section_one.content
    assert "Provided that" in section_one.content
    assert "Substituted" not in section_one.content
    assert "GAZETTE" not in section_one.content
    assert "Page 1" not in section_one.content

    section_318 = by_number["318"].content
    assert section_318.startswith("(1) Whoever")
    assert "(2) Whoever cheats" in section_318
    assert "Explanation." in section_318
    assert "sole cause" in section_318


def test_constitution_articles_schedules_and_omitted_clause(tmp_path: Path) -> None:
    path = _write_pdf(
        tmp_path / "constitution_of_india.pdf",
        [
            [
                "THE GAZETTE OF INDIA EXTRAORDINARY",
                "PART III",
                "FUNDAMENTAL RIGHTS",
                (
                    "19. Protection of certain rights regarding freedom of "
                    "speech, etc.—(1) All citizens shall have the right—"
                ),
                "(a) to freedom of speech and expression;",
                "(f) to acquire, hold and dispose of property.",
                (
                    "[Omitted by the Constitution (Forty-fourth Amendment) "
                    "Act, 1978.]"
                ),
                "Page 1",
            ],
            [
                "THE GAZETTE OF INDIA EXTRAORDINARY",
                (
                    "21. Protection of life and personal liberty.—No person "
                    "shall be deprived of his life or personal liberty except "
                    "according to procedure established by law."
                ),
                "SEVENTH SCHEDULE",
                "1. Defence of India and every part thereof.",
                "Page 2",
            ],
        ],
    )

    records = parse_pdf(path)
    by_number = {record.section_number: record for record in records}

    assert set(by_number) == {"19", "21", "SCHEDULE_VII"}
    article_19 = by_number["19"]
    assert article_19.metadata["omitted_clauses"] == ["19(1)(f)"]
    assert "[Omitted by the Constitution" in article_19.content
    assert article_19.status == "ACTIVE"

    assert "procedure established by law" in by_number["21"].content
    schedule = by_number["SCHEDULE_VII"]
    assert schedule.metadata["retrieval_unit"] == "SCHEDULE"
    assert "Defence of India" in schedule.content


def test_whole_omitted_section_is_preserved_and_marked(tmp_path: Path) -> None:
    path = _write_pdf(
        tmp_path / "negotiable_instruments_act_1881.pdf",
        [
            ["THE GAZETTE OF INDIA EXTRAORDINARY", "5. [Omitted.]", "Page 1"],
        ],
    )

    records = parse_pdf(path)

    assert records[0].section_number == "5"
    assert records[0].heading == "Omitted"
    assert records[0].content == "[Omitted.]"
    assert records[0].status == "REPEALED"


def test_parsing_is_deterministic_and_json_round_trips(tmp_path: Path) -> None:
    pdf = _act_pdf(tmp_path)
    first = [record.to_record() for record in parse_pdf(pdf)]
    second = [record.to_record() for record in parse_pdf(pdf)]
    assert first == second

    written = write_corpus_json(
        parse_pdf(pdf),
        tmp_path / "corpus",
    )
    assert len(written) == 1
    payload = json.loads(written[0].read_text(encoding="utf-8"))
    assert payload["act_code"] == "BNS_2023"
    assert payload["records"] == first
    assert {
        "act_code",
        "act_name",
        "section_number",
        "heading",
        "content",
        "status",
        "law_pack",
        "metadata",
    } <= set(payload["records"][0])


def test_parse_corpus_requires_supported_pdfs(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unrecognised"):
        resolve_source("mystery_act.pdf")

    with pytest.raises(ValueError, match="No PDF files"):
        parse_corpus(tmp_path)

    empty = _write_pdf(
        tmp_path / "consumer_protection_act_2019.pdf",
        [["THE GAZETTE OF INDIA EXTRAORDINARY", "Page 1"]],
    )
    with pytest.raises(ValueError, match="No sections or articles"):
        parse_pdf(empty)


def test_table_of_contents_dot_leaders_are_ignored(tmp_path: Path) -> None:
    path = _write_pdf(
        tmp_path / "information_technology_act_2000.pdf",
        [
            [
                "THE GAZETTE OF INDIA EXTRAORDINARY",
                "CONTENTS",
                "1. Short title and commencement....................12",
                (
                    "1. Short title and commencement.—(1) This Act may be "
                    "called the Information Technology Act, 2000."
                ),
                "Page 1",
            ],
        ],
    )

    records = parse_pdf(path)

    assert len(records) == 1
    assert "(1) This Act may be called" in records[0].content
    assert "...." not in records[0].content
