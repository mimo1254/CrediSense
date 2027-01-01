"""Rassemble le dossier de l'enquêteur depuis la base."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.findings import Investigation
from app.agents.investigator import investigate
from app.agents.tools import CaseFile
from app.config import Settings
from app.db.models import DecisionRecord, DocumentRecord
from app.dossiers import service
from app.schemas import LoanApplication, RuleHit

CLOSED = ("approved", "rejected", "disbursed")


def run(session: Session, record: DecisionRecord, settings: Settings) -> Investigation:
    application = LoanApplication.model_validate(record.application)
    documents = session.scalars(
        select(DocumentRecord).where(DocumentRecord.application_id == record.application_id)
    ).all()
    signals = [RuleHit.model_validate(s) for d in documents for s in d.signals]
    links = service.links_by_application(session).get(record.application_id, [])
    shared: dict[str, int] = {}
    for link in links:
        for kind in link.kinds:
            shared[kind] = shared.get(kind, 0) + 1

    similar: dict[str, int] = {}
    closed = select(DecisionRecord).where(
        DecisionRecord.stage.in_(CLOSED), DecisionRecord.id != record.id
    ).order_by(DecisionRecord.id.desc()).limit(500)
    for other in session.scalars(closed):
        amount = other.application["requested_amount"]
        if (other.application["loan_purpose"] == application.loan_purpose
                and 0.5 <= amount / application.requested_amount <= 1.5):
            similar[other.stage] = similar.get(other.stage, 0) + 1

    result = record.result
    case = CaseFile(
        application=application,
        risk_score=result["risk_assessment"]["risk_score"],
        contributions=result["risk_assessment"].get("feature_contributions", {}),
        model_used=result["risk_assessment"]["model_used"],
        rule_hits=[RuleHit.model_validate(h) for h in result["rule_hits"]],
        documents_checked=len(documents),
        document_signals=signals,
        links=[(count, kind) for kind, count in shared.items()],
        similar=similar,
    )
    ambiguous = (
        record.decision == "manual_review" or bool(links)
        or any(s.severity != "info" for s in signals)
    )
    return investigate(case, ambiguous, settings)
