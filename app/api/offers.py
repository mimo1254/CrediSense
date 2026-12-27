"""Téléchargement de l'offre (personnel ou propriétaire) et vérification publique."""
from __future__ import annotations

import hmac
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel

from app import offers
from app.api.applications import ApplicationId, SessionDep, _find
from app.auth import AnalystDep, ClientDep
from app.db.models import DecisionRecord

router = APIRouter()


class Verification(BaseModel):
    valid: bool
    requested_amount: float | None = None
    term_months: int | None = None
    approved_on: str | None = None


def _pdf(record: DecisionRecord | None, request: Request) -> Response:
    if record is None:
        raise HTTPException(404, "Demande introuvable")
    if record.stage not in offers.OFFERED:
        raise HTTPException(409, "L'offre n'existe qu'après approbation")
    settings = request.app.state.settings
    key = offers.seal_key(settings)
    if key is None:
        raise HTTPException(503, "Sceau non configuré (IDENTIFIER_SECRET)")
    return Response(
        offers.offer_pdf(record, key, settings.public_app_url),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="offre-{record.application_id}.pdf"'},
    )


@router.get("/dossiers/{application_id}/offer.pdf")
def staff_offer(
    application_id: ApplicationId, request: Request, session: SessionDep, user: AnalystDep
) -> Response:
    return _pdf(_find(session, application_id), request)


@router.get("/client/applications/{application_id}/offer.pdf")
def client_offer(
    application_id: ApplicationId, request: Request, session: SessionDep, user: ClientDep
) -> Response:
    record = _find(session, application_id)
    return _pdf(record if record and record.owner == user.sub else None, request)


@router.get("/verify/{application_id}")
def verify(
    application_id: ApplicationId,
    seal: Annotated[str, Query(pattern=r"^[0-9a-f]{64}$")],
    request: Request,
    session: SessionDep,
) -> Verification:
    """Public : ne dit rien tant que le sceau n'est pas exact. Aucun nom renvoyé."""
    record = _find(session, application_id)
    key = offers.seal_key(request.app.state.settings)
    if (
        record is None or key is None or record.stage not in offers.OFFERED
        or not hmac.compare_digest(offers.seal(record, key), seal)
    ):
        return Verification(valid=False)
    return Verification(
        valid=True,
        requested_amount=record.application["requested_amount"],
        term_months=record.application["term_months"],
        approved_on=offers.approval_date(record),
    )
