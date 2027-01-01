"""Outils de l'agent enquêteur : des vérifications déterministes, chacune avec sa preuve.

L'agent choisit quoi consulter ; il n'écrit jamais les constats. Aucun nom ni identifiant
de dossier dans les constats : ils peuvent être envoyés à un modèle de langage.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.schemas import LoanApplication, RuleHit
from app.agents.findings import Finding


@dataclass
class CaseFile:
    application: LoanApplication
    risk_score: float
    contributions: dict[str, float]
    model_used: str
    rule_hits: list[RuleHit]
    documents_checked: int
    document_signals: list[RuleHit]
    links: list[tuple[int, str]]  # (nombre de dossiers, type d'identifiant partagé)
    similar: dict[str, int]  # dossiers clos comparables : étape -> nombre


FEATURE_NAMES = {
    "applicant_age": "âge", "monthly_income": "revenu mensuel", "requested_amount": "montant demandé",
    "term_months": "durée", "months_employed": "ancienneté", "existing_monthly_debt": "dettes mensuelles",
    "open_credit_lines": "crédits ouverts", "prior_defaults": "incidents passés",
    "savings_balance": "épargne", "debt_to_income": "taux d'endettement",
    "loan_to_income": "montant / revenu annuel", "estimated_installment": "mensualité estimée",
    "savings_to_income": "épargne / revenu",
}


def _finding(tool: str, title: str, evidence: str, attention: bool, question: str = "") -> Finding:
    return Finding(tool=tool, title=title, evidence=evidence, attention=attention, question=question)


def check_payslip(case: CaseFile) -> list[Finding]:
    if not case.documents_checked:
        return [_finding("fiche_de_paie", "Aucune fiche de paie", "Le revenu déclaré n'est pas vérifié",
                         True, "Pouvez-vous déposer votre dernière fiche de paie ?")]
    if not case.document_signals:
        return [_finding("fiche_de_paie", "Fiche de paie sans signal",
                         f"{case.documents_checked} document(s) contrôlé(s)", False)]
    return [
        _finding("fiche_de_paie", s.title, s.evidence, s.severity != "info",
                 "Comment expliquez-vous l'écart constaté sur votre fiche de paie ?")
        for s in case.document_signals
    ]


def check_links(case: CaseFile) -> list[Finding]:
    if not case.links:
        return [_finding("reseau", "Aucun lien", "Aucun identifiant partagé avec un autre dossier", False)]
    return [
        _finding("reseau", "Identifiant partagé", f"{kind} commun avec {count} autre(s) dossier(s)",
                 True, f"Connaissez-vous une autre personne utilisant ce même identifiant ({kind}) ?")
        for count, kind in case.links
    ]


def check_budget(case: CaseFile) -> list[Finding]:
    app = case.application
    ratio = app.debt_to_income
    return [_finding(
        "budget", "Charge mensuelle",
        f"Mensualité hors intérêts {app.estimated_installment:.0f} DT, taux d'endettement {ratio:.0%}",
        ratio > 0.45,
        "Avez-vous d'autres revenus réguliers à justifier ?" if ratio > 0.45 else "",
    )]


def check_history(case: CaseFile) -> list[Finding]:
    total = sum(case.similar.values())
    if not total:
        return [_finding("historique", "Pas de précédent", "Aucun dossier comparable clos", False)]
    refused = case.similar.get("rejected", 0)
    return [_finding(
        "historique", "Dossiers comparables",
        f"{total} clos (même objet, montant proche) dont {refused} refusé(s)", refused * 2 > total,
    )]


def check_factors(case: CaseFile) -> list[Finding]:
    findings = [_finding("facteurs", hit.title, hit.evidence, True) for hit in case.rule_hits
                if not hit.id.startswith("DOC_")]
    if case.model_used == "gradient_boosting":
        up = sorted((v, k) for k, v in case.contributions.items() if v > 0)[-3:]
        if up:
            names = ", ".join(FEATURE_NAMES.get(k, k) for _, k in reversed(up))
            findings.append(_finding("facteurs", "Ce qui augmente le score du modèle", names, False))
    return findings or [_finding("facteurs", "Rien de notable",
                                 f"Risque du modèle {case.risk_score:.0%}, aucune règle", False)]


TOOLS: dict[str, tuple[str, Callable[[CaseFile], list[Finding]]]] = {
    "fiche_de_paie": ("Contrôle la fiche de paie et le revenu déclaré", check_payslip),
    "reseau": ("Cherche un identifiant partagé avec d'autres dossiers", check_links),
    "budget": ("Calcule la charge mensuelle et l'endettement", check_budget),
    "historique": ("Compare aux dossiers similaires déjà clos", check_history),
    "facteurs": ("Lit les règles déclenchées et les facteurs du score", check_factors),
}
# Vérifications imposées : le modèle de langage ne peut pas les sauter.
MANDATORY = ("fiche_de_paie", "reseau")
