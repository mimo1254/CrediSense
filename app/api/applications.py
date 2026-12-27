"""Endpoints des demandes de prêt. Tous exigent le rôle analyst ou admin."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import BaseModel, ConfigDict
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

SessionDep = Annotated[Session, Depends(get_session)]
ApplicationId = Annotated[str, Path(pattern=APPLICATION_ID_PATTERN)]


class DecisionSummary(BaseModel):
    """Ligne de liste : aucune donnée personnelle ou financière."""

    model_config = ConfigDict(from_attributes=True)

    application_id: str
    decision: DecisionType
    degraded: bool
    created_at: datetime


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
) -> list[DecisionSummary]:
    query = select(DecisionRecord).order_by(DecisionRecord.id.desc()).limit(limit).offset(offset)
    return [DecisionSummary.model_validate(r) for r in session.scalars(query)]
