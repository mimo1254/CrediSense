"""Entraîne et évalue le modèle de risque, puis le sauvegarde.

Usage : python -m app.ml.train
Utilise automatiquement le CSV Kaggle s'il est présent, sinon des données synthétiques.
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

from app.ml.data_loader import load_training_data
from app.ml.model import DEFAULT_MODEL_PATH, RiskModel


def main() -> None:
    X, y, feature_names, source = load_training_data()
    print(f"Source des données : {source} — {len(y)} exemples, {X.shape[1]} features.")
    print(f"Taux de défaut : {y.mean():.1%}")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    rm = RiskModel.train(X_train, y_train, feature_names)
    assert rm.model is not None

    proba = rm.model.predict_proba(X_test)[:, 1]
    pred = (proba >= 0.5).astype(int)

    print("\n=== Évaluation (jeu de test) ===")
    print(f"AUC ROC     : {roc_auc_score(y_test, proba):.3f}")
    print(f"Exactitude  : {accuracy_score(y_test, pred):.3f}")
    print(f"Précision   : {precision_score(y_test, pred, zero_division=0):.3f}")
    print(f"Rappel      : {recall_score(y_test, pred, zero_division=0):.3f}")
    print(f"Matrice de confusion :\n{confusion_matrix(y_test, pred)}")

    rm.save(DEFAULT_MODEL_PATH)
    print(f"\nModèle sauvegardé -> {DEFAULT_MODEL_PATH}")


if __name__ == "__main__":
    main()
