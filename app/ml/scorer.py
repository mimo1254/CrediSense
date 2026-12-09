"""Scoreur de risque déterministe et transparent.

C'est le repli (dégradation gracieuse) quand aucun modèle ML n'est entraîné.
Chaque règle déclenchée renvoie sa preuve et sa contribution -> 100% explicable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from app.schemas import LoanApplication, RuleHit


@dataclass
class ScoreResult:
    risk_score: float                 # probabilité de défaut estimée, 0..1
    contributions: dict[str, float]   # contribution (logit) par facteur
    reasons: list[str]
    rule_hits: list[RuleHit]


_BASE_LOGIT = -2.2  # ancre : un dossier sain tend vers une faible probabilité de défaut


def _rules(app: LoanApplication) -> list[tuple[str, str, float, bool, str]]:
    """(id, titre, poids logit, déclenchée ?, preuve)."""
    dti = app.debt_to_income
    annual_income = app.monthly_income * 12.0
    lti = app.requested_amount / annual_income
    sti = app.savings_balance / app.monthly_income
    return [
        ("DTI_HIGH", "Taux d'endettement élevé", 1.4, dti > 0.45,
         f"Taux d'endettement estimé {dti:.0%} (> 45%)"),
        ("DTI_SEVERE", "Taux d'endettement critique", 1.2, dti > 0.60,
         f"Taux d'endettement estimé {dti:.0%} (> 60%)"),
        ("PRIOR_DEFAULTS", "Incidents de paiement passés", 1.6, app.prior_defaults > 0,
         f"{app.prior_defaults} incident(s) de paiement déclaré(s)"),
        ("NO_JOB", "Sans emploi", 1.5, app.employment_status == "sans_emploi",
         "Situation professionnelle : sans emploi"),
        ("PRECARIOUS_JOB", "Emploi précaire (CDD)", 0.6, app.employment_status == "cdd",
         "Situation professionnelle : CDD"),
        ("LOAN_TO_INCOME", "Montant élevé vs revenu annuel", 1.0, lti > 0.5,
         f"Montant demandé = {lti:.0%} du revenu annuel (> 50%)"),
        ("SHORT_TENURE", "Faible ancienneté", 0.5,
         app.months_employed < 6 and app.employment_status != "retraite",
         f"Ancienneté dans l'emploi : {app.months_employed} mois (< 6)"),
        ("LOW_SAVINGS", "Épargne faible", 0.4, sti < 0.5,
         f"Épargne = {sti:.1f} mois de revenu (< 0,5)"),
        ("MANY_CREDITS", "Nombreux crédits ouverts", 0.5, app.open_credit_lines >= 4,
         f"{app.open_credit_lines} crédits déjà ouverts (>= 4)"),
    ]


def score_application(app: LoanApplication, high_risk_threshold: float = 0.5) -> ScoreResult:
    logit = _BASE_LOGIT
    contributions: dict[str, float] = {"_base": _BASE_LOGIT}
    reasons: list[str] = []
    rule_hits: list[RuleHit] = []

    for rid, title, weight, triggered, evidence in _rules(app):
        if triggered:
            logit += weight
            contributions[rid] = weight
            reasons.append(title)
            rule_hits.append(RuleHit(id=rid, title=title, weight=weight, evidence=evidence))

    risk_score = 1.0 / (1.0 + math.exp(-logit))
    if not reasons:
        reasons.append("Aucun facteur de risque majeur détecté")
    return ScoreResult(
        risk_score=risk_score,
        contributions=contributions,
        reasons=reasons,
        rule_hits=rule_hits,
    )
