from pathlib import Path

import pytest

from ingestion.chunker import build_chunk
from ingestion.ingest_cli import load_seed_data

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def records():
    statutes, crosswalks = load_seed_data(ROOT / "supabase" / "seed")
    by_key = {(record.act_code, record.section_number): record for record in statutes}
    return by_key, crosswalks


def test_seed_loader_separates_crosswalk(records):
    by_key, crosswalks = records
    assert len(by_key) == 57
    assert len(crosswalks) == 66
    assert ("IPC_1860", "420") not in by_key


def test_bns_318_keeps_subsections_and_explanation(records):
    by_key, _ = records
    record = by_key[("BNS_2023", "318")]
    chunk = build_chunk(record)
    hierarchy = chunk.metadata["hierarchy"]

    assert [part["label"] for part in hierarchy["subsections"]] == ["1", "2", "3", "4"]
    assert len(hierarchy["explanations"]) == 1
    assert "dishonest concealment" in hierarchy["explanations"][0]
    assert chunk.content == record.content
    assert chunk.metadata["token_estimate"] > 0


def test_bnss_173_keeps_both_provisos(records):
    by_key, _ = records
    record = by_key[("BNSS_2023", "173")]
    chunk = build_chunk(record)
    provisos = chunk.metadata["hierarchy"]["provisos"]

    assert [part["label"] for part in chunk.metadata["hierarchy"]["subsections"]] == [
        "1",
        "2",
        "3",
        "4",
    ]
    assert len(provisos) == 2
    assert any("Provided further that" in proviso for proviso in provisos)
    assert chunk.content == record.content


def test_article_226_is_explicit_excerpt(records):
    by_key, _ = records
    record = by_key[("CONSTITUTION_INDIA", "226")]
    chunk = build_chunk(record)

    assert [part["label"] for part in chunk.metadata["hierarchy"]["subsections"]] == [
        "1",
        "2",
    ]
    assert chunk.content.startswith("(1)")
    assert record.metadata.get("text_status") == "EXCERPT"


def test_long_section_is_not_truncated(records):
    by_key, _ = records
    record = by_key[("BNS_2023", "101")]
    chunk = build_chunk(record)

    assert chunk.metadata["is_long_section"] is True
    assert chunk.metadata["token_estimate"] > 800
    assert chunk.content == record.content
    assert len(chunk.metadata["hierarchy"]["explanations"]) == 2


def test_embedding_text_repeats_heading_for_lexical_weight(records):
    by_key, _ = records
    chunk = build_chunk(by_key[("BNSS_2023", "105")])
    assert chunk.embedding_text.count(chunk.heading) == 3
    assert chunk.heading in chunk.embedding_text
    assert chunk.content in chunk.embedding_text
