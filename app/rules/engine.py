"""Moteur de règles de politique de crédit.

Distinct du scoreur statistique de repli (app/ml/scorer.py) : ces règles encodent la
POLITIQUE métier et tournent TOUJOURS, en parallèle du modèle ML. Chaque règle déclenchée
porte sa preuve et sa sévérité (info | warn | knockout) -> décision explicable.
"""
from __future__ import annotations

import math

from pydantic import BaseModel

from app.schemas import LoanApplication, RuleHit, RulesResult

# rule_id -> (active, poids)
Overrides = dict[str, tuple[bool, float]]

# Saturation du score : convertit une somme de poids en probabilité 0..1 (monotone).
_SATURATION_K = 0.6
# Plancher imposé au score quand une règle éliminatoire est déclenchée.
_KNOCKOUT_FLOOR = 0.90


# Condition lisible de chaque règle ; un test vérifie qu'elle couvre tout le moteur.
_CONDITIONS = {
    "DTI_EXCESSIVE": "Taux d'endettement au-delà de 70 %",
    "DEFAULTS_SEVERE": "Au moins 3 incidents de paiement",
    "DTI_HIGH": "Taux d'endettement entre 45 % et 70 %",
    "LOAN_TO_INCOME_HIGH": "Montant demandé supérieur au revenu annuel",
    "NO_JOB_LARGE": "Sans emploi et montant supérieur à 6 mois de revenu",
    "RETIREMENT_OVERRUN": "Fin du prêt après 67 ans",
    "PRIOR_DEFAULTS_SOME": "1 ou 2 incidents de paiement",
    "MANY_CREDITS": "5 crédits ouverts ou plus",
    "THIN_FILE": "Aucun crédit ouvert et épargne inférieure à un mois de revenu",
}


class RuleInfo(BaseModel):
    id: str
    title: str
    severity: str
    weight: float
    condition: str
    enabled: bool = True


def rule_catalogue(overrides: Overrides | None = None) -> list[RuleInfo]:
    # Titres, poids et sévérités viennent du moteur : aucune copie à maintenir.
    sample = LoanApplication(
        application_id="CATALOGUE", applicant_name="-", applicant_age=30, monthly_income=1,
        requested_amount=1, term_months=12, loan_purpose="autre", employment_status="autre",
    )
    overrides = overrides or {}
    catalogue = []
    for rid, title, weight, severity, _, _ in _policy_rules(sample):
        enabled, weight = overrides.get(rid, (True, weight))
        catalogue.append(RuleInfo(id=rid, title=title, severity=severity, weight=weight,
                                  condition=_CONDITIONS[rid], enabled=enabled))
    return catalogue


def _policy_rules(app: LoanApplication) -> list[tuple[str, str, float, str, bool, str]]:
    """(id, titre, poids, sévérité, déclenchée ?, preuve)."""
    dti = app.debt_to_income
    annual_income = app.monthly_income * 12.0
    lti = app.requested_amount / annual_income
    end_age = app.applicant_age + app.term_months / 12.0
    return [
        ("DTI_EXCESSIVE", "Taux d'endettement excessif", 2.0, "knockout",
         dti > 0.70, f"Taux d'endettement estimé {dti:.0%} (> 70%)"),
        ("DEFAULTS_SEVERE", "Antécédents de défaut lourds", 2.0, "knockout",
         app.prior_defaults >= 3, f"{app.prior_defaults} incidents de paiement (>= 3)"),
        ("DTI_HIGH", "Taux d'endettement élevé", 1.2, "warn",
         0.45 < dti <= 0.70, f"Taux d'endettement estimé {dti:.0%} (45–70%)"),
        ("LOAN_TO_INCOME_HIGH", "Montant élevé vs revenu annuel", 1.0, "warn",
         lti > 1.0, f"Montant demandé = {lti:.0%} du revenu annuel (> 100%)"),
        ("NO_JOB_LARGE", "Sans emploi + montant important", 1.5, "warn",
         app.employment_status == "sans_emploi"
         and app.requested_amount > app.monthly_income * 6,
         "Sans emploi, montant demandé > 6 mois de revenu"),
        ("RETIREMENT_OVERRUN", "Prêt au-delà de l'âge de la retraite", 0.8, "warn",
         end_age > 67, f"Fin de prêt estimée à {end_age:.0f} ans (> 67)"),
        ("PRIOR_DEFAULTS_SOME", "Incident(s) de paiement passé(s)", 0.9, "warn",
         1 <= app.prior_defaults < 3, f"{app.prior_defaults} incident(s) de paiement"),
        ("MANY_CREDITS", "Nombreux crédits ouverts", 0.5, "info",
         app.open_credit_lines >= 5, f"{app.open_credit_lines} crédits ouverts (>= 5)"),
        ("THIN_FILE", "Dossier mince", 0.4, "info",
         app.open_credit_lines == 0 and app.savings_balance < app.monthly_income,
         "Aucun crédit ouvert et épargne < 1 mois de revenu"),
    ]


def evaluate_rules(app: LoanApplication, overrides: Overrides | None = None) -> RulesResult:
    overrides = overrides or {}
    hits: list[RuleHit] = []
    reasons: list[str] = []
    total_weight = 0.0
    has_knockout = False

    for rid, title, weight, severity, triggered, evidence in _policy_rules(app):
        enabled, weight = overrides.get(rid, (True, weight))
        if triggered and enabled:
            hits.append(
                RuleHit(id=rid, title=title, weight=weight, evidence=evidence, severity=severity)
            )
            reasons.append(title)
            total_weight += weight
            if severity == "knockout":
                has_knockout = True

    rule_score = 1.0 - math.exp(-_SATURATION_K * total_weight)
    if has_knockout:
        rule_score = max(rule_score, _KNOCKOUT_FLOOR)
    if not reasons:
        reasons.append("Aucune règle de politique déclenchée")

    return RulesResult(
        rule_score=round(rule_score, 4),
        rule_hits=hits,
        reasons=reasons,
        has_knockout=has_knockout,
    )
