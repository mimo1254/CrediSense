"""Chargement hybride des données d'entraînement.

- Si data/credit_risk_dataset.csv (dataset Kaggle "laotse") est présent, on l'utilise
  (données réelles).
- Sinon, on génère des données synthétiques (le repo marche sans téléchargement).

Dans les deux cas on passe par LoanApplication -> features : un espace de features unique.
Champs absents du dataset Kaggle (term_months, employment_status, épargne...) : défauts
documentés ; les colonnes informatives (âge, revenu, montant, défaut passé) portent le signal.
"""
from __future__ import annotations

import csv
import os
from typing import Literal

import numpy as np
from pydantic import ValidationError

from app.ml.dataset import generate_dataset
from app.ml.features import FEATURE_NAMES, application_to_vector
from app.schemas import LoanApplication

DEFAULT_CSV = os.path.join("data", "credit_risk_dataset.csv")

# loan_intent (Kaggle) -> loan_purpose (notre schéma)
_INTENT_MAP = {
    "PERSONAL": "personnel",
    "EDUCATION": "etudes",
    "MEDICAL": "autre",
    "VENTURE": "professionnel",
    "HOMEIMPROVEMENT": "immobilier",
    "DEBTCONSOLIDATION": "personnel",
}


def _row_to_application(row: dict[str, str], idx: int) -> LoanApplication | None:
    try:
        age = int(float(row["person_age"]))
        annual_income = float(row["person_income"])
        monthly_income = annual_income / 12.0

        emp_raw = (row.get("person_emp_length") or "").strip()
        emp_years = min(float(emp_raw), 60.0) if emp_raw else 0.0
        months_employed = int(round(emp_years * 12))

        purpose = _INTENT_MAP.get((row.get("loan_intent") or "").upper(), "autre")
        amount = float(row["loan_amnt"])
        prior = 1 if (row.get("cb_person_default_on_file") or "N").upper() == "Y" else 0

        return LoanApplication(
            application_id=f"KAG-{idx:06d}",
            applicant_name="Kaggle",
            applicant_age=age,
            monthly_income=monthly_income,
            requested_amount=amount,
            term_months=36,               # absent du dataset : défaut documenté
            loan_purpose=purpose,         # type: ignore[arg-type]
            employment_status="cdi",      # absent du dataset : défaut documenté
            months_employed=months_employed,
            prior_defaults=prior,
        )
    except (ValidationError, ValueError, KeyError):
        return None  # ligne aberrante (âge > 100, revenu nul, champ manquant) : ignorée


def load_training_data(
    csv_path: str = DEFAULT_CSV,
    n_synthetic: int = 4000,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, list[str], Literal["kaggle", "synthetic"]]:
    if os.path.exists(csv_path):
        X_rows: list[list[float]] = []
        y_rows: list[int] = []
        with open(csv_path, newline="", encoding="utf-8") as f:
            for idx, row in enumerate(csv.DictReader(f)):
                status = (row.get("loan_status") or "").strip()
                if status == "":
                    continue
                app = _row_to_application(row, idx)
                if app is None:
                    continue
                X_rows.append(application_to_vector(app))
                y_rows.append(int(float(status)))
        if X_rows:
            return (
                np.array(X_rows, dtype=float),
                np.array(y_rows, dtype=int),
                list(FEATURE_NAMES),
                "kaggle",
            )

    X, y, names = generate_dataset(n_synthetic, seed)
    return X, y, names, "synthetic"
