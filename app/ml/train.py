"""Entraîne, calibre, évalue et sauvegarde le modèle de risque avec sa fiche.

Usage : python -m app.ml.train
Utilise automatiquement le CSV Kaggle s'il est présent, sinon des données synthétiques.

Découpage : 60 % entraînement, 20 % validation (calibration, seuil), 20 % test (mesures).
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

from datetime import UTC, datetime

import numpy as np
from sklearn.model_selection import train_test_split

from app.ml import evaluation as ev
from app.ml.data_loader import load_training_data
from app.ml.model import DEFAULT_MODEL_PATH, RiskModel


def build(X: np.ndarray, y: np.ndarray, feature_names, source, seed: int = 42) -> RiskModel:
    X_train, X_rest, y_train, y_rest = train_test_split(
        X, y, test_size=0.4, random_state=seed, stratify=y
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_rest, y_rest, test_size=0.5, random_state=seed, stratify=y_rest
    )
    rm = RiskModel.train(X_train, y_train, feature_names)
    assert rm.model is not None
    val = rm.model.predict_proba(X_val)[:, 1]
    raw = rm.model.predict_proba(X_test)[:, 1]

    # La calibration n'est gardée que si elle améliore nettement la validation.
    platt = ev.fit_platt(val, y_val)
    calibrated = ev.scores(y_val, ev.apply_platt(val, platt)).brier < 0.99 * ev.scores(y_val, val).brier
    if calibrated:
        rm.platt = platt
        val, served = ev.apply_platt(val, platt), ev.apply_platt(raw, platt)
    else:
        served = raw

    best = min(ev.threshold_table(y_val, val), key=lambda r: r.cost_per_application)
    columns = list(feature_names)
    rm.card = ev.ModelCard(
        trained_at=datetime.now(UTC).isoformat(timespec="seconds"),
        data_source=source,
        train_size=len(y_train),
        test_size=len(y_test),
        default_rate=float(y.mean()),
        raw=ev.scores(y_test, raw),
        served=ev.scores(y_test, served),
        calibrated=calibrated,
        brier_baseline=float(np.mean((y_test - y_train.mean()) ** 2)),
        thresholds=ev.threshold_table(y_test, served),
        recommended_threshold=best.threshold,
        reliability=ev.reliability(y_test, served),
        importances=dict(zip(columns, map(float, rm.model.feature_importances_))),
        reference={
            **{n: ev.reference(X_train[:, columns.index(n)]) for n in ev.DRIFT_FEATURES},
            "risk_score": ev.reference(served),
        },
    )
    return rm


def main() -> None:
    X, y, feature_names, source = load_training_data()
    rm = build(X, y, feature_names, source)
    card = rm.card
    assert card is not None
    print(f"Source : {source}, {len(y)} exemples, défaut {card.default_rate:.1%}")
    print(f"AUC {card.served.auc:.3f} | précision moyenne {card.served.average_precision:.3f}")
    print(f"Brier {card.served.brier:.4f} (référence naïve {card.brier_baseline:.4f})")
    print(f"Calibration appliquée : {card.calibrated} | seuil conseillé {card.recommended_threshold}")
    rm.save(DEFAULT_MODEL_PATH)
    print(f"Modèle sauvegardé -> {DEFAULT_MODEL_PATH}")


if __name__ == "__main__":
    main()
