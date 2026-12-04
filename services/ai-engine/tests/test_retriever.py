import pytest

from ingestion.embeddings import LocalHashEmbedder
from rag.repository import PostgresStatuteRepository
from rag.retriever import Retriever, parse_references


@pytest.fixture(scope="module")
def repository(seeded_database):
    repo = PostgresStatuteRepository(seeded_database)
    try:
        yield repo
    finally:
        repo.close()


@pytest.fixture(scope="module")
def retriever(repository):
    return Retriever(repository, LocalHashEmbedder())


def test_parse_references_supports_both_orders_and_articles():
    refs = parse_references("Section 105 BNSS and Article 226, plus IPC 420")
    keys = {(ref.act_code, ref.section_number) for ref in refs}

    assert ("BNSS_2023", "105") in keys
    assert ("CONSTITUTION_INDIA", "226") in keys
    assert ("IPC_1860", "420") in keys


def test_parse_references_rejects_years_and_empty_numbers():
    assert parse_references("BNS 2023") == []
    assert parse_references("Section 0") == []


def test_ipc_420_retrieves_active_bns_318_with_crosswalk(retriever):
    hits = retriever.retrieve("IPC 420 cheating", limit=10)
    top_keys = [(hit.act_code, hit.section_number) for hit in hits[:3]]

    assert ("BNS_2023", "318") in top_keys
    bns_318 = next(
        hit for hit in hits if (hit.act_code, hit.section_number) == ("BNS_2023", "318")
    )
    assert any(
        mapping.old_act_code == "IPC_1860"
        and mapping.old_section == "420"
        and mapping.new_act_code == "BNS_2023"
        and mapping.new_section == "318"
        for mapping in bns_318.crosswalk
    )


def test_police_search_video_query_returns_bnss_105_in_top_three(retriever):
    hits = retriever.retrieve("police search without video recording", limit=10)
    top_keys = [(hit.act_code, hit.section_number) for hit in hits[:3]]

    assert ("BNSS_2023", "105") in top_keys


def test_law_pack_filter_excludes_criminal_corpus(retriever):
    hits = retriever.retrieve("cheating", limit=5, law_packs=["CONSTITUTION"])
    assert all(hit.law_pack == "CONSTITUTION" for hit in hits)
