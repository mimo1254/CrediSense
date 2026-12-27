"""Politique de crédit : catalogue des règles et aperçu sur un dossier non enregistré."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth import require_analyst
from app.rules.engine import RuleInfo, evaluate_rules, rule_catalogue
from app.schemas import AnalyzeApplicationRequest, RuleHit

router = APIRouter(prefix="/rules", dependencies=[Depends(require_analyst)])


@router.get("")
def list_rules() -> list[RuleInfo]:
    return rule_catalogue()


@router.post("/preview")
def preview(payload: AnalyzeApplicationRequest) -> list[RuleHit]:
    """Règles que déclencherait le dossier. Ni modèle, ni enregistrement."""
    return evaluate_rules(payload.application).rule_hits
