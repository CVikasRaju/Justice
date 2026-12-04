from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from app.agents.prompts import DISCLAIMER, build_messages
from app.agents.schemas import (
    AdvocateOutput,
    AnalysisRequest,
    AnalysisResponse,
    CitizenOutput,
    PoliceOutput,
    VerifiedCitationView,
)
from app.agents.state_machine import AgentState, CaseStateMachine
from app.llm.provider import LLMProvider
from app.security.pii_redactor import PIIRedactor
from rag.repository import HybridHit
from rag.retriever import Retriever
from rag.verifier import CitationVerifier, VerificationResult


class UnverifiableOutputError(Exception):
    def __init__(self, detail: str = "The answer could not be verified") -> None:
        super().__init__(detail)
        self.status_code = 502
        self.detail = detail


class AnalysisStore(Protocol):
    def save(
        self,
        user_id: uuid.UUID,
        case_id: uuid.UUID,
        analysis_type: str,
        structured_output: dict[str, Any],
        verified_citations: list[dict[str, Any]],
        citation_verification_passed: bool,
        model_used: str,
    ) -> None: ...


def _parse_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
    payload: Any = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("Model output is not a JSON object")
    return payload


def _rehydrate(value: Any, mapping: dict[str, str]) -> Any:  # noqa: ANN401
    if isinstance(value, str):
        return PIIRedactor.rehydrate(value, mapping)
    if isinstance(value, list):
        return [_rehydrate(item, mapping) for item in value]
    if isinstance(value, dict):
        return {key: _rehydrate(item, mapping) for key, item in value.items()}
    return value


_OUTPUT_MODELS: dict[str, type[BaseModel]] = {
    "citizen": CitizenOutput,
    "advocate": AdvocateOutput,
    "police_io": PoliceOutput,
}


class AnalysisPipeline:
    def __init__(
        self,
        *,
        retriever: Retriever,
        verifier: CitationVerifier,
        llm: LLMProvider,
        redactor: PIIRedactor,
        state_machine: CaseStateMachine,
        store: AnalysisStore | None = None,
    ) -> None:
        self._retriever = retriever
        self._verifier = verifier
        self._llm = llm
        self._redactor = redactor
        self._state_machine = state_machine
        self._store = store

    async def analyze(
        self,
        user_id: uuid.UUID,
        request: AnalysisRequest,
    ) -> AnalysisResponse:
        transition = self._state_machine.plan(request)
        if transition.state is AgentState.CLARIFY:
            return AnalysisResponse(
                state="CLARIFY",
                clarification_questions=list(transition.questions),
                disclaimer=DISCLAIMER,
                model_used=self._llm.model_name,
            )

        facts = {**request.facts, **request.clarification_answers}
        query_redaction, document_redaction, facts_redaction = self._redactor.redact_many(
            [
                request.query,
                request.document_text or "",
                json.dumps(facts, ensure_ascii=True),
            ]
        )
        mapping = {
            **query_redaction.mapping,
            **document_redaction.mapping,
            **facts_redaction.mapping,
        }

        redacted_request = request.model_copy(
            update={
                "query": query_redaction.redacted_text,
                "document_text": document_redaction.redacted_text or None,
                "facts": {},
                "clarification_answers": {},
            }
        )

        hits: list[HybridHit] = await asyncio.to_thread(
            self._retriever.retrieve,
            redacted_request.query,
            6,
            None,
        )
        messages = build_messages(
            redacted_request,
            hits,
            redacted_facts=facts_redaction.redacted_text,
        )

        raw_answer = ""
        result: VerificationResult | None = None
        sanitized: dict[str, Any] | None = None

        for attempt in range(2):
            raw_answer = await self._llm.complete(messages)
            feedback: str | None = None

            try:
                payload = _parse_json(raw_answer)
            except (ValueError, TypeError):
                feedback = "The previous answer was not valid JSON. Return only the JSON object."
                payload = None

            if payload is not None:
                try:
                    output_model = _OUTPUT_MODELS[request.role_mode]
                    output_model.model_validate(payload)
                except (KeyError, ValidationError) as exc:
                    error_count = (
                        exc.error_count()
                        if isinstance(exc, ValidationError)
                        else 0
                    )
                    feedback = (
                        "The previous answer did not match the required schema. "
                        f"Validation errors: {error_count}."
                    )

                sanitized, result = self._verifier.sanitize_structured_output(payload)
                if not result.verified:
                    removed = ", ".join(
                        f"{item.act_code or 'unknown'} {item.section_number or ''}".strip()
                        for item in result.unverified
                    )
                    feedback = (
                        "Every legal answer must cite at least one verified section. "
                        "Use only the retrieved statutes. "
                        f"These citations were removed: {removed}."
                    )
                elif result.requires_regeneration:
                    feedback = (
                        "These citations failed database verification and were removed: "
                        + ", ".join(
                            f"{item.act_code or 'unknown'} {item.section_number or ''}".strip()
                            for item in result.unverified
                        )
                        + ". Return the same answer with only verified citations."
                    )
                elif feedback is None:
                    break

            if attempt == 0 and feedback is not None:
                messages = [
                    *messages,
                    {"role": "assistant", "content": raw_answer},
                    {"role": "user", "content": feedback},
                ]
            elif feedback is not None:
                raise UnverifiableOutputError(
                    "The answer could not be verified against the bare-Act corpus"
                )

        if sanitized is None or result is None or not result.verified:
            raise UnverifiableOutputError(
                "The answer could not be verified against the bare-Act corpus"
            )
        if result.requires_regeneration:
            raise UnverifiableOutputError(
                "The answer still contained unverified citations after regeneration"
            )

        if request.case_id is not None and self._store is not None:
            await asyncio.to_thread(
                self._store.save,
                user_id,
                request.case_id,
                request.role_mode,
                sanitized,
                [citation.to_dict() for citation in result.verified],
                result.citation_verification_passed,
                self._llm.model_name,
            )

        rehydrated = _rehydrate(sanitized, mapping)
        output = _OUTPUT_MODELS[request.role_mode].model_validate(rehydrated)
        citations = [
            VerifiedCitationView(
                act_code=citation.act_code,
                section_number=citation.section_number,
                heading=citation.heading,
                canonical_text=citation.canonical_text,
                status=citation.status,
                quote_snippet=citation.quote_snippet,
                cited_subsection=citation.cited_subsection,
            )
            for citation in result.verified
        ]

        return AnalysisResponse(
            state="ANALYZE",
            output=output,
            verified_citations=citations,
            citation_verification_passed=result.citation_verification_passed,
            unverified_citations_removed=len(result.unverified),
            requires_regeneration=result.requires_regeneration,
            disclaimer=DISCLAIMER,
            model_used=self._llm.model_name,
        )
