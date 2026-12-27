"""Évaluation complète d'une demande : ML + règles + fusion.

Point d'intégration consommé par le pipeline de décision (Phase 4). Ne rend PAS la
décision finale (approve/manual_review/reject) : il assemble les éléments explicables.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.ml.model import RiskModel
from app.rules.engine import Overrides, evaluate_rules
from app.rules.fusion import fuse
from app.schemas import FusionResult, LoanApplication, RiskAssessment, RulesResult


@dataclass
class Assessment:
    risk: RiskAssessment       # score ML (ou repli déterministe)
    rules: RulesResult         # règles de politique déclenchées
    fusion: FusionResult       # risque fusionné ML + règles


def assess_application(
    app: LoanApplication, model: RiskModel, overrides: Overrides | None = None
) -> Assessment:
    risk = model.predict(app)
    rules = evaluate_rules(app, overrides)
    fusion = fuse(risk.risk_score, rules.rule_score, rules.has_knockout)
    return Assessment(risk=risk, rules=rules, fusion=fusion)
