"""Explicabilité des prédictions ML, en cascade.

SHAP (si installé et fonctionnel) -> importances globales du modèle (repli).
Aucune exception ne remonte : l'explicabilité ne doit jamais casser une décision.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def explain_instance(
    model, vector: Sequence[float], feature_names: Sequence[str]
) -> dict[str, float]:
    x = np.asarray(vector, dtype=float).reshape(1, -1)

    # 1) SHAP si disponible (import paresseux : dépendance optionnelle).
    try:
        import shap

        explainer = shap.TreeExplainer(model)
        values = explainer.shap_values(x)
        if isinstance(values, list):      # anciennes versions : une entrée par classe
            values = values[-1]
        arr = np.asarray(values)
        if arr.ndim == 3:                 # (n, features, classes)
            arr = arr[:, :, -1]
        contrib = arr.reshape(-1)[: len(feature_names)]
        return {name: float(v) for name, v in zip(feature_names, contrib)}
    except Exception:
        pass

    # 2) Repli : importances globales du modèle.
    importances = getattr(model, "feature_importances_", None)
    if importances is not None:
        return {name: float(v) for name, v in zip(feature_names, importances)}
    return {}
