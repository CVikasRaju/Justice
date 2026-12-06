import asyncio
import json

from app.agents.schemas import AnalysisRequest
from tests.phase2_support import Harness, citation, citizen_payload


def _run(
    phase2: Harness,
    request: AnalysisRequest,
    *payloads: dict[str, object],
) -> dict[str, object]:
    user = phase2.create_user(tier="advocate_pro")
    phase2.llm.script(*[json.dumps(payload) for payload in payloads])
    response = asyncio.run(phase2.services.pipeline.analyze(user.id, request))  # type: ignore[union-attr]
    return response.model_dump()


def _citations(response: dict[str, object]) -> set[tuple[str, str]]:
    return {
        (str(item["act_code"]), str(item["section_number"]))
        for item in response["verified_citations"]  # type: ignore[union-attr]
    }


def test_ipc_420_fraud_retrieves_and_cites_active_bns_318(phase2: Harness) -> None:
    hits = phase2.retriever.retrieve("IPC 420 fraud", limit=5)
    assert any(
        (hit.act_code, hit.section_number) == ("BNS_2023", "318") for hit in hits
    )

    response = _run(
        phase2,
        AnalysisRequest(
            role_mode="citizen",
            query="IPC 420 fraud",
            domain="CRIMINAL",
            facts={
                "jurisdiction_state": "Karnataka",
                "fir_registered": True,
                "arrest_status": False,
            },
        ),
        citizen_payload(citation("BNS", "318")),
    )

    assert ("BNS_2023", "318") in _citations(response)
    assert response["citation_verification_passed"] is True


def test_arrest_without_grounds_cites_article_22_and_bnss(phase2: Harness) -> None:
    response = _run(
        phase2,
        AnalysisRequest(
            role_mode="citizen",
            query="arrested without being told grounds or produced before magistrate",
            domain="CONSTITUTIONAL",
            facts={"jurisdiction_state": "Karnataka", "arrest_status": True},
        ),
        citizen_payload(
            citation("Article", "22"),
            citation("BNSS", "35"),
        ),
    )

    assert ("CONSTITUTION_INDIA", "22") in _citations(response)
    assert ("BNSS_2023", "35") in _citations(response)
    assert response["citation_verification_passed"] is True


def test_house_search_without_recording_cites_bnss_105(phase2: Harness) -> None:
    hits = phase2.retriever.retrieve(
        "house search conducted without audio-video recording",
        limit=5,
    )
    assert any(
        (hit.act_code, hit.section_number) == ("BNSS_2023", "105") for hit in hits
    )

    response = _run(
        phase2,
        AnalysisRequest(
            role_mode="citizen",
            query="house search conducted without audio-video recording",
            domain="CRIMINAL",
            facts={
                "jurisdiction_state": "Karnataka",
                "fir_registered": True,
                "arrest_status": False,
            },
        ),
        citizen_payload(citation("BNSS", "105")),
    )

    assert ("BNSS_2023", "105") in _citations(response)


def test_zero_fir_refusal_cites_bnss_173(phase2: Harness) -> None:
    hits = phase2.retriever.retrieve(
        "police refusing FIR because crime happened in another district",
        limit=5,
    )
    assert any(
        (hit.act_code, hit.section_number) == ("BNSS_2023", "173") for hit in hits
    )

    response = _run(
        phase2,
        AnalysisRequest(
            role_mode="citizen",
            query="police refusing FIR because crime happened in another district",
            domain="CRIMINAL",
            facts={
                "jurisdiction_state": "Karnataka",
                "fir_registered": False,
                "arrest_status": False,
            },
        ),
        citizen_payload(citation("BNSS", "173")),
    )

    assert ("BNSS_2023", "173") in _citations(response)


def test_fake_bns_9999_is_stripped_and_never_reaches_the_client(phase2: Harness) -> None:
    response = _run(
        phase2,
        AnalysisRequest(
            role_mode="citizen",
            query="IPC 420 cheating",
            domain="CRIMINAL",
            facts={
                "jurisdiction_state": "Karnataka",
                "fir_registered": True,
                "arrest_status": False,
            },
        ),
        citizen_payload(
            citation("BNS", "9876"),
            citation("Constitution", "550"),
        ),
        citizen_payload(citation("BNS", "318")),
    )

    citations = _citations(response)
    assert ("BNS_2023", "318") in citations
    assert all(section not in {"9876", "550"} for _, section in citations)
    assert phase2.llm.calls == 2
    assert "9876" in phase2.llm.messages_seen[1][-1]["content"]
    assert "550" in phase2.llm.messages_seen[1][-1]["content"]
