"""Contrôles de cohérence. Chaque signal porte sa preuve.

severity "warn" = signal fort (envoie en examen manuel), "info" = indice faible.
"""
from __future__ import annotations

from app.schemas import PayslipFields, RuleHit

INCOME_TOLERANCE = 0.10  # primes, arrondis
EDITING_TOOLS = ("photoshop", "gimp", "canva", "ilovepdf", "smallpdf", "sejda", "pdfescape")


def _signal(rule_id: str, title: str, evidence: str, strong: bool) -> RuleHit:
    return RuleHit(
        id=rule_id,
        title=title,
        weight=1.0 if strong else 0.2,
        evidence=evidence,
        severity="warn" if strong else "info",
    )


def check_document(
    declared_income: float,
    fields: PayslipFields,
    tools: str,
    reused_on: list[str],
) -> list[RuleHit]:
    signals: list[RuleHit] = []
    net, gross = fields.net_salary, fields.gross_salary

    if net is None:
        signals.append(_signal(
            "DOC_UNREADABLE", "Salaire net introuvable",
            "Aucun montant « net à payer » lu (format non prévu ou document scanné)", False,
        ))
    elif declared_income > net * (1 + INCOME_TOLERANCE):
        signals.append(_signal(
            "DOC_INCOME_MISMATCH", "Revenu déclaré supérieur à la fiche de paie",
            f"Déclaré {declared_income:.0f}, net sur la fiche {net:.0f}", True,
        ))
    if net is not None and gross is not None and net > gross:
        signals.append(_signal(
            "DOC_NET_OVER_GROSS", "Net supérieur au brut",
            f"Net {net:.0f} > brut {gross:.0f}", True,
        ))
    if reused_on:
        signals.append(_signal(
            "DOC_REUSED", "Document déjà fourni pour une autre demande",
            f"Même fichier que sur : {', '.join(reused_on[:5])}", True,
        ))
    found = [tool for tool in EDITING_TOOLS if tool in tools.lower()]
    if found:
        signals.append(_signal(
            "DOC_EDITING_TOOL", "Logiciel d'édition dans les métadonnées",
            f"Métadonnées : {', '.join(found)} (indice faible)", False,
        ))
    return signals
