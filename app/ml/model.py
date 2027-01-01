"""Modèle de risque de défaut : entraînement, persistance, prédiction explicable.

Dégradation gracieuse : sans modèle entraîné, `predict` bascule sur le scoreur
déterministe (repli), et la réponse reste explicable.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier

from app.ml.evaluation import ModelCard, apply_platt
from app.ml.explain import explain_instance
from app.ml.features import FEATURE_NAMES, application_to_vector
from app.ml.scorer import score_application
from app.schemas import LoanApplication, RiskAssessment

DEFAULT_MODEL_PATH = os.path.join("data", "models", "risk_model.joblib")
HIGH_RISK_THRESHOLD = 0.5


@dataclass
class RiskModel:
    model: GradientBoostingClassifier | None = None
    feature_names: tuple[str, ...] = field(default=FEATURE_NAMES)
    platt: tuple[float, float] | None = None  # calibration, si elle a été retenue
    card: ModelCard | None = None

    # --- entraînement / persistance -------------------------------------------
    @classmethod
    def train(cls, X, y, feature_names=FEATURE_NAMES, seed: int = 42) -> "RiskModel":
        clf = GradientBoostingClassifier(random_state=seed)
        clf.fit(np.asarray(X, dtype=float), np.asarray(y, dtype=int))
        return cls(model=clf, feature_names=tuple(feature_names))

    def save(self, path: str = DEFAULT_MODEL_PATH) -> None:
        if self.model is None:
            raise ValueError("Aucun modèle entraîné à sauvegarder.")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        joblib.dump({
            "model": self.model,
            "feature_names": list(self.feature_names),
            "platt": self.platt,
            "card": self.card.model_dump() if self.card else None,
        }, path)

    @classmethod
    def load(cls, path: str = DEFAULT_MODEL_PATH) -> "RiskModel":
        if not os.path.exists(path):
            return cls(model=None)  # repli déterministe
        payload = joblib.load(path)
        card = payload.get("card")  # absent des anciens fichiers
        return cls(
            model=payload["model"],
            feature_names=tuple(payload["feature_names"]),
            platt=payload.get("platt"),
            card=ModelCard.model_validate(card) if card else None,
        )

    # --- prédiction ------------------------------------------------------------
    def predict(
        self, app: LoanApplication, threshold: float = HIGH_RISK_THRESHOLD
    ) -> RiskAssessment:
        if self.model is None:
            result = score_application(app, high_risk_threshold=threshold)
            return RiskAssessment(
                risk_score=round(result.risk_score, 4),
                is_high_risk=result.risk_score >= threshold,
                model_used="none",
                feature_contributions=result.contributions,
            )

        vector = application_to_vector(app)
        proba = float(self.model.predict_proba(np.asarray([vector], dtype=float))[0, 1])
        if self.platt:
            proba = float(apply_platt(proba, self.platt))
        return RiskAssessment(
            risk_score=round(proba, 4),
            is_high_risk=proba >= threshold,
            model_used="gradient_boosting",
            feature_contributions=explain_instance(self.model, vector, self.feature_names),
        )
