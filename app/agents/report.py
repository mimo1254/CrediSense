"""Rédaction du rapport : LLM local (Ollama) si configuré, sinon gabarit déterministe.

Le LLM ne rédige QUE le texte. La décision est déjà prise et il ne peut pas la changer.
Seuls la décision, les scores et les preuves des règles lui sont envoyés (ni nom, ni
identifiant du demandeur).
"""
from __future__ import annotations

import logging

import httpx
from pydantic import BaseModel, Field

from app.assessment import Assessment
from app.config import Settings
from app.schemas import DecisionType

logger = logging.getLogger(__name__)

_LABELS: dict[DecisionType, str] = {
    "approved": "Demande approuvée",
    "manual_review": "Demande à examiner manuellement",
    "rejected": "Demande refusée",
}

_SYSTEM = (
    "Tu es analyste crédit. Rédige en français, en 3 à 5 phrases, la justification d'une "
    "décision déjà prise. N'utilise que les faits fournis. Ne change pas la décision et "
    "n'invente aucun chiffre."
)


class LLMReport(BaseModel):
    """Sortie structurée attendue du LLM."""

    report: str = Field(min_length=20, max_length=2000)


def build_facts(decision: DecisionType, a: Assessment) -> str:
    lines = [
        f"Décision : {_LABELS[decision]}.",
        a.fusion.explanation,
    ]
    lines += [f"- {hit.title} : {hit.evidence}" for hit in a.rules.rule_hits]
    if not a.rules.rule_hits:
        lines.append("- Aucune règle de politique déclenchée.")
    return "\n".join(lines)


def _ask_ollama(facts: str, settings: Settings) -> str:
    response = httpx.post(
        f"{settings.ollama_base_url.rstrip('/')}/api/chat",
        json={
            "model": settings.ollama_model,
            "messages": [
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": facts},
            ],
            "format": LLMReport.model_json_schema(),
            "think": False,
            "stream": False,
            "options": {"temperature": 0},
        },
        timeout=settings.ollama_timeout_seconds,
    )
    response.raise_for_status()
    return LLMReport.model_validate_json(response.json()["message"]["content"]).report


def write_report(decision: DecisionType, a: Assessment, settings: Settings) -> tuple[str, bool]:
    """Retourne (rapport, degraded). degraded=True si le texte vient du gabarit."""
    facts = build_facts(decision, a)
    if settings.ollama_model:
        try:
            return _ask_ollama(facts, settings), False
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Ollama indisponible, repli déterministe : %s", type(exc).__name__)
    return facts, True
