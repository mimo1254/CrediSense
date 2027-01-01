"""Évaluation du modèle : discrimination, calibration, seuils et dérive (PSI).

Tout est mesuré sur des données que le modèle n'a pas vues à l'entraînement.
"""
from __future__ import annotations

import math
from typing import Literal

import numpy as np
from pydantic import BaseModel
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

# Hypothèse de coût : accorder à un futur défaillant coûte 5 fois plus que refuser un bon dossier.
COST_MISSED_DEFAULT = 5
COST_FALSE_ALARM = 1
# Variables suivies pour la dérive (les indicatrices one-hot sont ignorées).
DRIFT_FEATURES = (
    "applicant_age", "monthly_income", "requested_amount", "term_months",
    "debt_to_income", "loan_to_income", "savings_balance", "prior_defaults",
)
MIN_DRIFT_SAMPLE = 100


class ThresholdRow(BaseModel):
    threshold: float
    precision: float
    recall: float
    flagged_share: float
    cost_per_application: float


class ReliabilityBin(BaseModel):
    predicted: float
    observed: float
    count: int


class Scores(BaseModel):
    auc: float
    average_precision: float
    brier: float


class Reference(BaseModel):
    """Répartition à l'entraînement : bornes des tranches et part de chacune."""

    edges: list[float]
    shares: list[float]


class ModelCard(BaseModel):
    trained_at: str
    data_source: Literal["kaggle", "synthetic"]
    train_size: int
    test_size: int
    default_rate: float
    raw: Scores
    served: Scores
    calibrated: bool
    brier_baseline: float  # prédire toujours le taux moyen
    thresholds: list[ThresholdRow]
    recommended_threshold: float
    reliability: list[ReliabilityBin]
    importances: dict[str, float]
    reference: dict[str, Reference]


class Drift(BaseModel):
    feature: str
    psi: float
    status: Literal["stable", "watch", "drift"]


def fit_platt(probabilities: np.ndarray, labels: np.ndarray) -> tuple[float, float]:
    """Calibration de Platt : une régression logistique sur le logit de la probabilité."""
    model = LogisticRegression(alpha=1e-6).fit(_logit(probabilities).reshape(-1, 1), labels)
    return float(model.coef_[0, 0]), float(model.intercept_[0])


def apply_platt(probabilities, platt: tuple[float, float]) -> np.ndarray:
    a, b = platt
    return 1.0 / (1.0 + np.exp(-(a * _logit(np.asarray(probabilities, dtype=float)) + b)))


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def scores(labels: np.ndarray, probabilities: np.ndarray) -> Scores:
    return Scores(
        auc=float(roc_auc_score(labels, probabilities)),
        average_precision=float(average_precision_score(labels, probabilities)),
        brier=float(brier_score_loss(labels, probabilities)),
    )


def threshold_table(labels: np.ndarray, probabilities: np.ndarray) -> list[ThresholdRow]:
    rows = []
    for step in range(1, 16):
        threshold = round(step * 0.05, 2)
        flagged = probabilities >= threshold
        caught = int((flagged & (labels == 1)).sum())
        missed = int((~flagged & (labels == 1)).sum())
        false_alarm = int((flagged & (labels == 0)).sum())
        cost = missed * COST_MISSED_DEFAULT + false_alarm * COST_FALSE_ALARM
        rows.append(ThresholdRow(
            threshold=threshold,
            precision=caught / (caught + false_alarm) if caught + false_alarm else 0.0,
            recall=caught / (caught + missed) if caught + missed else 0.0,
            flagged_share=float(flagged.mean()),
            cost_per_application=cost / len(labels),
        ))
    return rows


def reliability(labels: np.ndarray, probabilities: np.ndarray) -> list[ReliabilityBin]:
    index = np.minimum((probabilities * 10).astype(int), 9)
    return [
        ReliabilityBin(
            predicted=float(probabilities[index == i].mean()),
            observed=float(labels[index == i].mean()),
            count=int((index == i).sum()),
        )
        for i in range(10)
        if (index == i).any()
    ]


def reference(values: np.ndarray) -> Reference:
    edges = np.unique(np.quantile(values, np.linspace(0.1, 0.9, 9)))
    return Reference(edges=edges.tolist(), shares=_shares(values, edges))


def _shares(values, edges) -> list[float]:
    index = np.searchsorted(edges, values, side="right")
    return (np.bincount(index, minlength=len(edges) + 1) / len(values)).tolist()


def psi(ref: Reference, values) -> float:
    """Population Stability Index : 0 = même répartition qu'à l'entraînement."""
    current = _shares(np.asarray(values, dtype=float), np.asarray(ref.edges))
    total = 0.0
    for expected, actual in zip(ref.shares, current):
        expected, actual = max(expected, 1e-4), max(actual, 1e-4)
        total += (actual - expected) * math.log(actual / expected)
    return total


def drift_status(value: float) -> Literal["stable", "watch", "drift"]:
    # Repères usuels : < 0,1 stable ; 0,1 à 0,25 à surveiller ; au-delà, dérive.
    return "stable" if value < 0.1 else "watch" if value < 0.25 else "drift"
