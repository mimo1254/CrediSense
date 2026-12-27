"""Politique de crédit : catalogue, aperçu, essai sur l'historique et réglage."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.agents.graph import decide
from app.api.applications import SessionDep
from app.auth import ManagerDep, limit_writes, require_analyst
from app.db.models import DecisionRecord, RuleSettingRecord
from app.rules.engine import Overrides, RuleInfo, evaluate_rules, rule_catalogue
from app.rules.fusion import fuse
from app.rules.settings import load_overrides
from app.schemas import AnalyzeApplicationRequest, DecisionType, LoanApplication, RuleHit

router = APIRouter(prefix="/rules", dependencies=[Depends(require_analyst)])


class RuleChange(BaseModel):
    enabled: bool
    weight: float = Field(ge=0, le=5, allow_inf_nan=False)


class BacktestRequest(BaseModel):
    changes: dict[str, RuleChange] = Field(max_length=50)


class Change(BaseModel):
    application_id: str
    before: DecisionType
    after: DecisionType


class Backtest(BaseModel):
    total: int
    before: dict[DecisionType, int]
    after: dict[DecisionType, int]
    changed: list[Change]


def _known(rule_ids: list[str]) -> None:
    unknown = set(rule_ids) - {r.id for r in rule_catalogue()}
    if unknown:
        raise HTTPException(422, "Règle inconnue")


@router.get("")
def list_rules(session: SessionDep) -> list[RuleInfo]:
    return rule_catalogue(load_overrides(session))


@router.post("/preview")
def preview(payload: AnalyzeApplicationRequest, session: SessionDep) -> list[RuleHit]:
    """Règles que déclencherait le dossier. Ni modèle, ni enregistrement."""
    return evaluate_rules(payload.application, load_overrides(session)).rule_hits


@router.post("/backtest")
def backtest(payload: BacktestRequest, session: SessionDep) -> Backtest:
    """Rejoue l'historique avec les réglages proposés. N'écrit rien.

    Le score du modèle est celui enregistré ; les signaux documentaires sont ignorés
    des deux côtés, pour ne mesurer que l'effet des règles.
    """
    _known(list(payload.changes))
    current = load_overrides(session)
    proposed: Overrides = {**current, **{k: (c.enabled, c.weight) for k, c in payload.changes.items()}}
    before = dict.fromkeys(("approved", "manual_review", "rejected"), 0)
    after = dict(before)
    changed = []
    records = session.scalars(select(DecisionRecord).order_by(DecisionRecord.id.desc()).limit(2000))
    total = 0
    for record in records:
        application = LoanApplication.model_validate(record.application)
        score = record.result["risk_assessment"]["risk_score"]
        verdicts = []
        for overrides in (current, proposed):
            rules = evaluate_rules(application, overrides)
            fusion = fuse(score, rules.rule_score, rules.has_knockout)
            verdicts.append(decide(fusion.fused_score, fusion.has_knockout))
        total += 1
        before[verdicts[0]] += 1
        after[verdicts[1]] += 1
        if verdicts[0] != verdicts[1]:
            changed.append(
                Change(application_id=record.application_id, before=verdicts[0], after=verdicts[1])
            )
    return Backtest(total=total, before=before, after=after, changed=changed[:100])


@router.put("", status_code=204, dependencies=[Depends(limit_writes)])
def save(payload: BacktestRequest, session: SessionDep, user: ManagerDep) -> None:
    _known(list(payload.changes))
    for rule_id, change in payload.changes.items():
        session.merge(
            RuleSettingRecord(
                rule_id=rule_id, enabled=change.enabled, weight=change.weight,
                updated_by=user.sub,
            )
        )
    session.commit()
