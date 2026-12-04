"""Fact-extraction state machine.

A legal answer is only attempted once the facts that change the applicable
provision are present. Missing jurisdiction, FIR/arrest status, consumer amount
or property state produces targeted clarification questions instead of an
invented assumption.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.agents.schemas import AnalysisRequest

_CRIMINAL_TERMS = {
    "ipc",
    "bns",
    "fir",
    "police",
    "cheating",
    "theft",
    "arrest",
    "charge sheet",
    "crime",
    "criminal",
}
_CONSTITUTIONAL_TERMS = {
    "article",
    "constitution",
    "fundamental right",
    "writ",
    "habeas corpus",
    "magistrate",
    "arrested",
}
_CYBER_TERMS = {"cyber", "online fraud", "upi", "phishing", "otp", "digital arrest"}
_CONSUMER_TERMS = {"consumer", "deficiency of service", "refund", "product"}
_PROPERTY_TERMS = {"property", "tenant", "landlord", "rent", "eviction", "title"}


class AgentState(StrEnum):
    INTAKE = "INTAKE"
    CLARIFY = "CLARIFY"
    ANALYZE = "ANALYZE"


@dataclass(frozen=True)
class Transition:
    state: AgentState
    domain: str
    questions: tuple[str, ...] = ()


def infer_domain(query: str) -> str:
    lowered = query.lower()
    if any(term in lowered for term in _CYBER_TERMS):
        return "CYBER"
    if any(term in lowered for term in _CONSUMER_TERMS):
        return "CONSUMER"
    if any(term in lowered for term in _PROPERTY_TERMS):
        return "PROPERTY"
    if any(term in lowered for term in _CONSTITUTIONAL_TERMS):
        return "CONSTITUTIONAL"
    if any(term in lowered for term in _CRIMINAL_TERMS):
        return "CRIMINAL"
    return "CRIMINAL"


class CaseStateMachine:
    def plan(self, request: AnalysisRequest) -> Transition:
        domain = (request.domain or infer_domain(request.query)).upper()
        facts = {**request.facts, **request.clarification_answers}
        missing: list[str] = []

        if not facts.get("jurisdiction_state"):
            missing.append("Which State or Union Territory did this incident happen in?")

        if domain == "CRIMINAL":
            if "fir_registered" not in facts:
                missing.append("Has an FIR been registered, and at which police station?")
            if "arrest_status" not in facts:
                missing.append("Has anyone been arrested or detained yet?")
        elif domain == "CONSTITUTIONAL":
            if "arrest_status" not in facts:
                missing.append("Has the person been arrested or produced before a magistrate?")
        elif domain == "CONSUMER":
            if not facts.get("amount_involved"):
                missing.append("What amount or value is involved in the consumer dispute?")
        elif domain == "PROPERTY" and not facts.get("property_state"):
            missing.append("Which State is the property located in?")

        if missing:
            return Transition(
                state=AgentState.CLARIFY,
                domain=domain,
                questions=tuple(missing[:4]),
            )

        return Transition(state=AgentState.ANALYZE, domain=domain)
