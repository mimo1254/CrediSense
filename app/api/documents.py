"""Contrôle d'une fiche de paie pour une demande déjà analysée."""
from __future__ import annotations

import hashlib
import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.applications import ApplicationId, SessionDep, _find
from app.auth import AnalystDep, limit_writes, require_analyst
from app.db.models import DecisionRecord, DocumentRecord
from app.documents.checks import check_document
from app.dossiers.service import log
from app.documents.extract import MAX_PDF_BYTES, InvalidDocument, parse_payslip, read_pdf
from app.schemas import DocumentCheck, DocumentReport, RuleHit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/applications", dependencies=[Depends(require_analyst)])

# Marge pour l'enveloppe multipart autour du fichier.
MAX_UPLOAD_BODY = MAX_PDF_BYTES + 64 * 1024


def _escalate(record: DecisionRecord, signals: list[RuleHit]) -> None:
    """Un signal fort envoie un dossier approuvé en examen manuel. Jamais de refus."""
    strong = [s for s in signals if s.severity == "warn"]
    if not strong:
        return
    result = dict(record.result)
    result["rule_hits"] = [*result["rule_hits"], *(s.model_dump() for s in strong)]
    result["reasons"] = [*result["reasons"], *(f"Document : {s.title}" for s in strong)]
    if result["decision"] == "approved":
        result["decision"] = "manual_review"
        result["confidence"] = 0.5
        result["report"] = (
            "Décision après contrôle du document : examen manuel.\n"
            f"Analyse initiale du dossier :\n{result['report']}"
        )
        record.decision = "manual_review"
    record.result = result  # nouvel objet : SQLAlchemy détecte le changement


def store_payslip(
    session: Session, record: DecisionRecord, file: UploadFile, actor: str, role: str
) -> DocumentReport:
    """Contrôle et enregistre une fiche de paie (personnel ou client propriétaire)."""
    application_id = record.application_id
    data = file.file.read(MAX_PDF_BYTES + 1)
    try:
        text, tools = read_pdf(data)
    except InvalidDocument as exc:
        raise HTTPException(422, str(exc)) from None

    digest = hashlib.sha256(data).hexdigest()
    seen = session.scalars(
        select(DocumentRecord.application_id).where(DocumentRecord.sha256 == digest)
    ).all()
    duplicate = HTTPException(409, "Ce document a déjà été contrôlé pour cette demande")
    if application_id in seen:
        raise duplicate

    fields = parse_payslip(text)
    signals = check_document(record.application["monthly_income"], fields, tools, sorted(seen))
    session.add(
        DocumentRecord(
            application_id=application_id,
            sha256=digest,
            created_by=actor,
            fields=fields.model_dump(),
            signals=[s.model_dump() for s in signals],
        )
    )
    _escalate(record, signals)
    log(session, application_id, actor, role, "document", "Fiche de paie déposée", visible=True)
    decision = record.decision
    try:
        session.commit()
    except IntegrityError:
        raise duplicate from None
    logger.info("Document contrôlé pour %s par %s", application_id, actor)
    return DocumentReport(
        application_id=application_id, fields=fields, signals=signals, decision=decision
    )


@router.post(
    "/{application_id}/documents",
    status_code=201,
    max_body_size=MAX_UPLOAD_BODY,
    dependencies=[Depends(limit_writes)],
)
def check_payslip(
    application_id: ApplicationId,
    file: UploadFile,
    session: SessionDep,
    user: AnalystDep,
) -> DocumentReport:
    record = _find(session, application_id)
    if record is None:
        raise HTTPException(404, "Demande introuvable")
    return store_payslip(session, record, file, user.sub, user.role)


@router.get("/{application_id}/documents")
def list_checks(application_id: ApplicationId, session: SessionDep) -> list[DocumentCheck]:
    record = _find(session, application_id)
    if record is None:
        raise HTTPException(404, "Demande introuvable")
    query = (
        select(DocumentRecord)
        .where(DocumentRecord.application_id == application_id)
        .order_by(DocumentRecord.id.desc())
    )
    return [
        DocumentCheck(
            declared_income=record.application["monthly_income"],
            fields=d.fields,
            signals=d.signals,
            created_at=d.created_at,
        )
        for d in session.scalars(query)
    ]
