"""Fusion du score ML et du score de règles.

Fusion probabiliste "OR" : fused = 1 - (1 - ml) * (1 - rule). Un dossier est risqué si
le modèle OU les règles le signalent. Résultat borné, monotone, et toujours >= chaque
composante -> décision explicable (on garde ML, règles et fusion séparés).
"""
from __future__ import annotations

from app.schemas import FusionResult


def _clamp01(x: float) -> float:
    return min(max(float(x), 0.0), 1.0)


def fuse(ml_score: float, rule_score: float, has_knockout: bool = False) -> FusionResult:
    ml = _clamp01(ml_score)
    rule = _clamp01(rule_score)
    fused = 1.0 - (1.0 - ml) * (1.0 - rule)

    explanation = (
        f"Fusion OR : risque ML = {ml:.0%}, règles = {rule:.0%} "
        f"→ risque fusionné = {fused:.0%}."
    )
    if has_knockout:
        explanation += " Règle éliminatoire (knockout) déclenchée."

    return FusionResult(
        fused_score=round(fused, 4),
        ml_score=round(ml, 4),
        rule_score=round(rule, 4),
        has_knockout=has_knockout,
        explanation=explanation,
    )
