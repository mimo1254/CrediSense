"""Fiche du modèle en service et dérive des demandes reçues. Réservé au personnel."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.api.applications import SessionDep
from app.auth import require_analyst
from app.db.models import DecisionRecord
from app.ml import evaluation as ev
from app.ml.features import application_to_features
from app.schemas import LoanApplication

router = APIRouter(prefix="/model", dependencies=[Depends(require_analyst)])


class ModelStatus(BaseModel):
    card: ev.ModelCard | None
    sample_size: int
    min_sample: int = ev.MIN_DRIFT_SAMPLE
    drift: list[ev.Drift]


@router.get("")
def model_status(request: Request, session: SessionDep) -> ModelStatus:
    card = request.app.state.model.card
    query = select(DecisionRecord).order_by(DecisionRecord.id.desc()).limit(2000)
    records = session.scalars(query).all()
    drift: list[ev.Drift] = []
    # Sous ce volume, l'indice varie au hasard : mieux vaut ne rien afficher.
    if card and len(records) >= ev.MIN_DRIFT_SAMPLE:
        rows = [
            application_to_features(LoanApplication.model_validate(r.application))
            for r in records
        ]
        values = {name: [row[name] for row in rows] for name in ev.DRIFT_FEATURES}
        values["risk_score"] = [r.result["risk_assessment"]["risk_score"] for r in records]
        for name, ref in card.reference.items():
            value = ev.psi(ref, values[name])
            drift.append(ev.Drift(feature=name, psi=round(value, 4), status=ev.drift_status(value)))
    return ModelStatus(card=card, sample_size=len(records), drift=drift)
