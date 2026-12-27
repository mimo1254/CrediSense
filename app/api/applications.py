"""Endpoints des demandes de prêt. Tous exigent le rôle analyst ou admin."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Annotated, get_args

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.graph import analyze_application
from app.auth import AnalystDep, limit_writes, require_analyst
from app.db.models import DecisionRecord
from app.db.session import get_session
from app.schemas import (
    APPLICATION_ID_PATTERN,
    AnalyzeApplicationRequest,
    AnalyzeApplicationResponse,
    DecisionType,
)

logger = logging.getLogger(__name__)

# La dépendance au niveau du routeur protège aussi les futurs endpoints ajoutés ici.
router = APIRouter(prefix="/applications", dependencies=[Depends(require_analyst)])

stats_router = APIRouter(dependencies=[Depends(require_analyst)])

SessionDep = Annotated[Session, Depends(get_session)]
ApplicationId = Annotated[str, Path(pattern=APPLICATION_ID_PATTERN)]


class DecisionSummary(BaseModel):
    """Ligne de liste : aucune donnée personnelle ou financière."""

    application_id: str
    decision: DecisionType
    degraded: bool
    risk_score: float
    created_at: datetime


class Stats(BaseModel):
    """Agrégats sans donnée personnelle."""

    total: int
    by_decision: dict[DecisionType, int]
    average_risk: float
    risk_histogram: list[int] = Field(description="10 tranches de 0 à 100 %")


def _find(session: Session, application_id: str) -> DecisionRecord | None:
    query = select(DecisionRecord).where(DecisionRecord.application_id == application_id)
    return session.scalar(query)


@router.post("/analyze", status_code=201, dependencies=[Depends(limit_writes)])
def analyze(
    payload: AnalyzeApplicationRequest,
    request: Request,
    session: SessionDep,
    user: AnalystDep,
) -> AnalyzeApplicationResponse:
    application = payload.application
    duplicate = HTTPException(409, "Cette demande a déjà été analysée")
    if _find(session, application.application_id):
        raise duplicate

    decision = analyze_application(
        application, model=request.app.state.model, settings=request.app.state.settings
    )
    session.add(
        DecisionRecord(
            application_id=application.application_id,
            created_by=user.sub,
            decision=decision.decision,
            degraded=decision.degraded,
            application=application.model_dump(mode="json"),
            result=decision.model_dump(mode="json"),
        )
    )
    try:
        session.commit()
    except IntegrityError:  # deux requêtes simultanées avec le même identifiant
        raise duplicate from None
    logger.info("Décision %s créée par %s", application.application_id, user.sub)
    return AnalyzeApplicationResponse(decision=decision)


@router.get("/{application_id}")
def read_decision(application_id: ApplicationId, session: SessionDep) -> AnalyzeApplicationResponse:
    record = _find(session, application_id)
    if record is None:
        raise HTTPException(404, "Demande introuvable")
    return AnalyzeApplicationResponse.model_validate({"decision": record.result})


@router.get("")
def list_decisions(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    decision: DecisionType | None = None,
    q: Annotated[str | None, Query(pattern=APPLICATION_ID_PATTERN)] = None,
) -> list[DecisionSummary]:
    query = select(DecisionRecord).order_by(DecisionRecord.id.desc()).limit(limit).offset(offset)
    if decision:
        query = query.where(DecisionRecord.decision == decision)
    if q:
        query = query.where(DecisionRecord.application_id.contains(q, autoescape=True))
    return [
        DecisionSummary(
            application_id=r.application_id,
            decision=r.decision,
            degraded=r.degraded,
            risk_score=r.result["risk_assessment"]["risk_score"],
            created_at=r.created_at,
        )
        for r in session.scalars(query)
    ]


@stats_router.get("/stats")
def stats(session: SessionDep) -> Stats:
    # shortcut: agrégation en Python sur toute la table ; passer en SQL au-delà
    # de quelques milliers de dossiers.
    risk = DecisionRecord.result["risk_assessment"]["risk_score"].as_float()
    rows = session.execute(select(DecisionRecord.decision, risk)).all()
    by_decision = dict.fromkeys(get_args(DecisionType), 0)
    histogram = [0] * 10
    for decision, score in rows:
        by_decision[decision] += 1
        histogram[min(int(score * 10), 9)] += 1
    average = sum(score for _, score in rows) / len(rows) if rows else 0.0
    return Stats(
        total=len(rows),
        by_decision=by_decision,
        average_risk=average,
        risk_histogram=histogram,
    )
