"""Générateur de données synthétiques réalistes (aucune donnée personnelle réelle).

Un vrai processus de défaut (logit sur les facteurs de risque + bruit) produit des
étiquettes cohérentes avec les features -> le modèle a réellement quelque chose à
apprendre. Reproductible via seed.
"""
from __future__ import annotations

import numpy as np

from app.ml.features import EMPLOYMENT_STATUSES, FEATURE_NAMES, LOAN_PURPOSES, application_to_vector
from app.schemas import LoanApplication


def generate_applications(n: int, seed: int = 42) -> tuple[list[LoanApplication], np.ndarray]:
    rng = np.random.default_rng(seed)
    emp_choices = np.array(EMPLOYMENT_STATUSES)
    emp_p = np.array([0.45, 0.15, 0.12, 0.10, 0.08, 0.05, 0.05])
    purp_choices = np.array(LOAN_PURPOSES)
    purp_p = np.array([0.25, 0.20, 0.25, 0.12, 0.10, 0.08])

    apps: list[LoanApplication] = []
    labels: list[int] = []

    for i in range(n):
        age = int(rng.integers(21, 66))
        monthly_income = float(np.clip(rng.lognormal(mean=7.8, sigma=0.5), 400, 20000))
        employment = str(rng.choice(emp_choices, p=emp_p))
        if employment == "sans_emploi":
            months_employed = 0
        elif employment == "retraite":
            months_employed = int(rng.integers(60, 400))
        else:
            months_employed = int(rng.integers(0, 240))
        purpose = str(rng.choice(purp_choices, p=purp_p))
        # Les cas "à zéro" (pas de dette, pas d'épargne) et les petits prêts doivent exister :
        # sinon le modèle les traite comme des anomalies.
        amount = float(np.clip(monthly_income * rng.uniform(0.2, 15), 500, 200000))
        term = int(rng.choice([12, 24, 36, 48, 60, 84, 120]))
        has_debt = rng.random() < 0.6
        existing_debt = float(monthly_income * rng.uniform(0.01, 0.4)) if has_debt else 0.0
        open_lines = 1 + int(rng.poisson(0.8)) if has_debt else 0
        prior_defaults = int(rng.poisson(0.2))
        has_savings = rng.random() < 0.85
        savings = float(min(rng.lognormal(mean=7.0, sigma=1.3), 100000)) if has_savings else 0.0

        app = LoanApplication(
            application_id=f"SYN-{i:06d}",
            applicant_name="Synthetic",
            applicant_age=age,
            monthly_income=monthly_income,
            requested_amount=amount,
            term_months=term,
            loan_purpose=purpose,            # type: ignore[arg-type]
            employment_status=employment,    # type: ignore[arg-type]
            months_employed=months_employed,
            existing_monthly_debt=existing_debt,
            open_credit_lines=open_lines,
            prior_defaults=prior_defaults,
            savings_balance=savings,
        )

        # Processus de défaut "vrai" (logit) cohérent avec les facteurs de risque.
        dti = app.debt_to_income
        lti = amount / (monthly_income * 12.0)
        sti = savings / monthly_income
        logit = (
            -2.4
            + 2.6 * max(dti - 0.35, 0.0)
            + 0.9 * prior_defaults
            + 1.2 * max(lti - 0.4, 0.0)
            + (1.4 if employment == "sans_emploi" else 0.0)
            + (0.5 if employment == "cdd" else 0.0)
            - 0.3 * min(sti, 3.0)
            - 0.002 * months_employed
        )
        p = 1.0 / (1.0 + np.exp(-logit))
        labels.append(int(rng.random() < p))
        apps.append(app)

    return apps, np.array(labels, dtype=int)


def generate_dataset(n: int = 4000, seed: int = 42) -> tuple[np.ndarray, np.ndarray, list[str]]:
    apps, y = generate_applications(n, seed)
    X = np.array([application_to_vector(a) for a in apps], dtype=float)
    return X, y, list(FEATURE_NAMES)
