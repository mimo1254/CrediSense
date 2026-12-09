"""Transformation LoanApplication -> vecteur de features nommées.

Les noms sont conservés d'un bout à l'autre pour que l'explicabilité (SHAP ou repli)
puisse pointer la donnée exacte qui a pesé sur le score.
"""
from __future__ import annotations

from app.schemas import LoanApplication

# Ordre canonique des modalités (sert aux encodages one-hot).
EMPLOYMENT_STATUSES: tuple[str, ...] = (
    "cdi", "cdd", "independant", "fonctionnaire", "retraite", "sans_emploi", "autre",
)
LOAN_PURPOSES: tuple[str, ...] = (
    "auto", "immobilier", "personnel", "professionnel", "etudes", "autre",
)

NUMERIC_FEATURES: tuple[str, ...] = (
    "applicant_age",
    "monthly_income",
    "requested_amount",
    "term_months",
    "months_employed",
    "existing_monthly_debt",
    "open_credit_lines",
    "prior_defaults",
    "savings_balance",
    "debt_to_income",
    "loan_to_income",
    "estimated_installment",
    "savings_to_income",
)

# Liste canonique et stable des features (numériques, puis one-hot).
FEATURE_NAMES: tuple[str, ...] = (
    *NUMERIC_FEATURES,
    *(f"emp_{s}" for s in EMPLOYMENT_STATUSES),
    *(f"purpose_{p}" for p in LOAN_PURPOSES),
)


def application_to_features(app: LoanApplication) -> dict[str, float]:
    """Construit le dictionnaire {nom_feature: valeur} pour une demande."""
    annual_income = app.monthly_income * 12.0
    feats: dict[str, float] = {
        "applicant_age": float(app.applicant_age),
        "monthly_income": float(app.monthly_income),
        "requested_amount": float(app.requested_amount),
        "term_months": float(app.term_months),
        "months_employed": float(app.months_employed),
        "existing_monthly_debt": float(app.existing_monthly_debt),
        "open_credit_lines": float(app.open_credit_lines),
        "prior_defaults": float(app.prior_defaults),
        "savings_balance": float(app.savings_balance),
        "debt_to_income": float(app.debt_to_income),
        "loan_to_income": float(app.requested_amount / annual_income),
        "estimated_installment": float(app.estimated_installment),
        "savings_to_income": float(app.savings_balance / app.monthly_income),
    }
    for s in EMPLOYMENT_STATUSES:
        feats[f"emp_{s}"] = 1.0 if app.employment_status == s else 0.0
    for p in LOAN_PURPOSES:
        feats[f"purpose_{p}"] = 1.0 if app.loan_purpose == p else 0.0
    return feats


def application_to_vector(app: LoanApplication) -> list[float]:
    """Vecteur ordonné selon FEATURE_NAMES (list[float], sans dépendance numpy)."""
    feats = application_to_features(app)
    return [feats[name] for name in FEATURE_NAMES]
