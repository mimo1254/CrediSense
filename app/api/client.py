"""Espace du demandeur. Chaque requête est limitée à ses propres dossiers."""
from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile
from sqlalchemy import select

from app.api.applications import ApplicationId, SessionDep
from app.api.documents import MAX_UPLOAD_BODY, store_payslip
from app.auth import ClientDep, limit_writes, require_client
from app.db.models import DecisionRecord
from app.dossiers import service
from app.dossiers.schemas import ClientDossier, ClientMessage, ClientRequest
from app.schemas import LoanApplication

router = APIRouter(prefix="/client/applications", dependencies=[Depends(require_client)])
MAX_PER_CLIENT = 20


def _own(session: SessionDep, application_id: str, owner: str) -> DecisionRecord:
    record = session.scalar(
        select(DecisionRecord).where(
            DecisionRecord.application_id == application_id, DecisionRecord.owner == owner
        )
    )
    if record is None:  # même réponse que pour un dossier inexistant
        raise HTTPException(404, "Demande introuvable")
    return record


def _mine(session: SessionDep, owner: str) -> list[DecisionRecord]:
    query = select(DecisionRecord).where(DecisionRecord.owner == owner)
    return list(session.scalars(query.order_by(DecisionRecord.id.desc())))


@router.get("")
def list_mine(session: SessionDep, user: ClientDep) -> list[ClientDossier]:
    return [service.client_view(session, r) for r in _mine(session, user.sub)]


@router.post("", status_code=201, dependencies=[Depends(limit_writes)])
def submit(
    payload: ClientRequest, request: Request, session: SessionDep, user: ClientDep
) -> ClientDossier:
    if len(_mine(session, user.sub)) >= MAX_PER_CLIENT:
        raise HTTPException(409, "Nombre maximal de demandes atteint")
    application = LoanApplication(
        application_id=f"CS-{secrets.token_hex(4).upper()}",
        **payload.model_dump(exclude={"contact"}),
    )
    record = service.create_dossier(
        session, application, model=request.app.state.model, settings=request.app.state.settings,
        actor=user.sub, role=user.role, owner=user.sub, contact=payload.contact,
        owner_email=user.email,
    )
    session.commit()
    return service.client_view(session, record)


@router.get("/{application_id}")
def read_mine(application_id: ApplicationId, session: SessionDep, user: ClientDep) -> ClientDossier:
    return service.client_view(session, _own(session, application_id, user.sub))


@router.post(
    "/{application_id}/documents", status_code=201, max_body_size=MAX_UPLOAD_BODY,
    dependencies=[Depends(limit_writes)],
)
def upload(
    application_id: ApplicationId, file: UploadFile, session: SessionDep, user: ClientDep
) -> ClientDossier:
    record = _own(session, application_id, user.sub)
    store_payslip(session, record, file, user.sub, user.role)  # signaux non renvoyés au client
    return service.client_view(session, record)


@router.post("/{application_id}/messages", status_code=204, dependencies=[Depends(limit_writes)])
def message(
    application_id: ApplicationId, payload: ClientMessage, session: SessionDep, user: ClientDep
) -> None:
    _own(session, application_id, user.sub)
    service.log(session, application_id, user.sub, user.role, "message", payload.text, visible=True)
    session.commit()
