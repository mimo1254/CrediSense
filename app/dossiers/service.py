"""Cycle de vie d'un dossier : création, transitions, journal, liens, copilote, mesures."""
from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import notifications
from app.agents.graph import analyze_application
from app.config import Settings
from app.db.models import DecisionRecord, DocumentRecord, EventRecord, IdentifierRecord
from app.dossiers.schemas import (
    ClientDossier,
    Contact,
    Copilot,
    DossierCard,
    Event,
    Link,
    Performance,
    Stage,
    StageStats,
)
from app.rules.settings import load_overrides
from app.schemas import LoanApplication

STAGES: tuple[Stage, ...] = (
    "verification", "decision", "committee", "approved", "rejected", "disbursed"
)
STAGE_LABELS: dict[Stage, str] = {
    "verification": "Vérification des pièces",
    "decision": "Décision de l'analyste",
    "committee": "Comité de crédit",
    "approved": "Approuvé",
    "rejected": "Refusé",
    "disbursed": "Débloqué",
}
# Délai visé par étape, en heures.
SLA_HOURS: dict[Stage, int] = {"verification": 48, "decision": 24, "committee": 72, "approved": 48}
COMMITTEE_AMOUNT = 50_000
CLOSED_STAGES: tuple[Stage, ...] = ("rejected", "disbursed")
_KIND_LABELS = {
    "phone": "téléphone", "email": "e-mail", "national_id": "pièce d'identité",
    "document": "document identique",
}


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)  # SQLite perd le fuseau


def hours_in_stage(record: DecisionRecord) -> float:
    since = _utc(record.stage_since or record.created_at)
    return round((datetime.now(UTC) - since).total_seconds() / 3600, 1)


def overdue(record: DecisionRecord) -> bool:
    limit = SLA_HOURS.get(record.stage)
    return limit is not None and hours_in_stage(record) > limit


def log(
    session: Session, application_id: str, actor: str, role: str, kind: str, text: str,
    visible: bool = False,
) -> None:
    session.add(
        EventRecord(
            application_id=application_id, actor=actor, role=role, kind=kind, text=text,
            visible_to_client=visible,
        )
    )


def _digest(kind: str, value: str, settings: Settings) -> str:
    key = settings.identifier_secret or settings.supabase_jwt_secret or "credisense-local"
    normalized = "".join(c for c in value.lower() if c.isalnum() or c in "@+")
    return hmac.new(key.encode(), f"{kind}:{normalized}".encode(), hashlib.sha256).hexdigest()


def create_dossier(
    session: Session, application: LoanApplication, *, model, settings: Settings, actor: str,
    role: str, owner: str | None = None, contact: Contact | None = None,
    owner_email: str | None = None,
) -> DecisionRecord:
    """Analyse puis enregistre. L'appelant fait le commit."""
    decision = analyze_application(
        application, model=model, settings=settings, overrides=load_overrides(session)
    )
    record = DecisionRecord(
        application_id=application.application_id,
        created_by=actor,
        owner=owner,
        owner_email=owner_email,
        stage="verification",
        stage_since=datetime.now(UTC),
        decision=decision.decision,
        degraded=decision.degraded,
        application=application.model_dump(mode="json"),
        result=decision.model_dump(mode="json"),
    )
    session.add(record)
    session.flush()
    for kind, value in (contact.model_dump() if contact else {}).items():
        if value:
            session.add(
                IdentifierRecord(
                    application_id=record.application_id,
                    kind=kind,
                    digest=_digest(kind, value, settings),
                )
            )
    log(session, record.application_id, actor, role, "created", "Demande déposée", visible=True)
    log(session, record.application_id, "moteur", "system", "analysis",
        f"Analyse automatique : recommandation « {decision.decision} »")
    return record


# --- Transitions ----------------------------------------------------------------------

def _needs_committee(record: DecisionRecord) -> bool:
    return (
        record.application["requested_amount"] >= COMMITTEE_AMOUNT
        or record.decision == "rejected"  # approuver contre l'avis du moteur
    )


def next_stages(record: DecisionRecord, role: str) -> list[Stage]:
    manager = role in ("manager", "admin")
    match record.stage:
        case "verification":
            return ["decision"]
        case "decision":
            approve: Stage = "committee" if _needs_committee(record) else "approved"
            return [approve, "rejected", "verification"]
        case "committee":
            return ["approved", "rejected", "verification"] if manager else []
        case "approved":
            return ["disbursed"] if manager else []
        case _:
            return []


def comment_required(record: DecisionRecord, targets: list[Stage]) -> list[Stage]:
    """Aller contre la recommandation ou redemander des pièces doit être justifié."""
    against = {"approved", "committee"} if record.decision != "approved" else {"rejected"}
    return [t for t in targets if t in against or t == "verification"]


class TransitionError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def transition(
    session: Session, record: DecisionRecord, to: Stage, comment: str, actor: str, role: str
) -> None:
    allowed = next_stages(record, role)
    if to not in allowed:
        raise TransitionError(409, "Transition impossible pour ce dossier ou ce rôle")
    if to in comment_required(record, allowed) and len(comment.strip()) < 10:
        raise TransitionError(422, "Justification d'au moins 10 caractères requise")
    record.stage = to
    record.stage_since = datetime.now(UTC)
    if to == "approved":
        record.approved_at = record.stage_since
    notifications.queue(
        session, record, f"Votre demande {record.application_id} : {STAGE_LABELS[to]}",
        f"Bonjour,\n\nVotre demande est à l'étape « {STAGE_LABELS[to]} ».\n"
        "Connectez-vous à votre espace pour le détail.\n\nCrediSense (démonstration)",
    )
    log(session, record.application_id, actor, role, "stage", f"Étape : {STAGE_LABELS[to]}",
        visible=True)
    if comment.strip():
        log(session, record.application_id, actor, role, "comment", comment.strip())


# --- Lecture --------------------------------------------------------------------------

def events(session: Session, application_id: str, *, client: bool = False) -> list[Event]:
    query = select(EventRecord).where(EventRecord.application_id == application_id)
    if client:
        query = query.where(EventRecord.visible_to_client)
    return [Event.model_validate(e) for e in session.scalars(query.order_by(EventRecord.id))]


def shared_groups(session: Session) -> list[tuple[str, list[str]]]:
    """(type, dossiers) pour chaque donnée présente sur au moins deux dossiers.

    shortcut: regroupement en Python sur toute la base ; passer en SQL au-delà
    de quelques milliers de dossiers.
    """
    seen: dict[tuple[str, str], set[str]] = {}
    for row in session.scalars(select(IdentifierRecord)):
        seen.setdefault((row.kind, row.digest), set()).add(row.application_id)
    for row in session.scalars(select(DocumentRecord)):
        seen.setdefault(("document", row.sha256), set()).add(row.application_id)
    return [(_KIND_LABELS[kind], sorted(ids)) for (kind, _), ids in seen.items() if len(ids) > 1]


def links_by_application(session: Session) -> dict[str, list[Link]]:
    found: dict[str, dict[str, set[str]]] = {}
    for kind, ids in shared_groups(session):
        for one in ids:
            for other in ids:
                if one != other:
                    found.setdefault(one, {}).setdefault(other, set()).add(kind)
    return {
        one: [Link(application_id=o, kinds=sorted(k)) for o, k in sorted(others.items())]
        for one, others in found.items()
    }


def card(record: DecisionRecord, links: int) -> DossierCard:
    return DossierCard(
        application_id=record.application_id,
        applicant_name=record.application["applicant_name"],
        requested_amount=record.application["requested_amount"],
        stage=record.stage,
        recommendation=record.decision,
        risk_score=record.result["risk_assessment"]["risk_score"],
        hours_in_stage=hours_in_stage(record),
        overdue=overdue(record),
        links=links,
        created_at=_utc(record.created_at),
    )


def awaiting_reply(stage: Stage, history: list[Event]) -> bool:
    """Vrai si des questions attendent encore un message du demandeur."""
    if stage in CLOSED_STAGES:
        return False
    for event in reversed(history):
        if event.role == "client" and event.kind == "message":
            return False
        if event.kind == "questions":
            return True
    return False


def client_view(session: Session, record: DecisionRecord) -> ClientDossier:
    documents = session.scalars(
        select(DocumentRecord.id).where(DocumentRecord.application_id == record.application_id)
    ).all()
    history = events(session, record.application_id, client=True)
    return ClientDossier(
        application_id=record.application_id,
        requested_amount=record.application["requested_amount"],
        term_months=record.application["term_months"],
        stage=record.stage,
        documents=len(documents),
        created_at=_utc(record.created_at),
        events=history,
        awaiting_reply=awaiting_reply(record.stage, history),
    )


def copilot(record: DecisionRecord, documents: int, links: list[Link]) -> Copilot:
    """Résumé et prochaine action, à base de règles (aucun modèle de langage)."""
    application, result = record.application, record.result
    alerts = [h["title"] for h in result["rule_hits"]]
    summary = (
        f"{application['applicant_name']} demande {application['requested_amount']:.0f} DT sur "
        f"{application['term_months']} mois. Risque {result['risk_assessment']['risk_score']:.0%}, "
        f"{len(alerts)} alerte(s), {documents} document(s) contrôlé(s), "
        f"{len(links)} dossier(s) lié(s)."
    )
    if record.stage in ("rejected", "disbursed"):
        action, message = "Dossier clos.", "Votre dossier est clos."
    elif links:
        action = "Vérifier les dossiers liés avant toute décision."
        message = "Votre dossier est en cours de vérification."
    elif not documents:
        action = "Demander une fiche de paie."
        message = "Merci de déposer votre dernière fiche de paie dans votre espace."
    elif record.stage == "verification":
        action = "Pièces contrôlées : passer à la décision."
        message = "Vos pièces sont reçues, votre dossier passe en étude."
    elif record.stage == "committee":
        action = "Présenter le dossier au comité."
        message = "Votre dossier est examiné par le comité de crédit."
    elif record.stage == "approved":
        action = "Préparer le déblocage des fonds."
        message = "Votre demande est approuvée."
    else:
        action = "Décider, en justifiant tout écart avec la recommandation."
        message = "Votre dossier est à l'étude."
    return Copilot(summary=summary, next_action=action, client_message=message)


def performance(session: Session) -> Performance:
    records = session.scalars(select(DecisionRecord)).all()
    stages = []
    for stage in STAGES:
        here = [r for r in records if r.stage == stage]
        stages.append(
            StageStats(
                stage=stage,
                count=len(here),
                overdue=sum(overdue(r) for r in here),
                average_hours=round(sum(map(hours_in_stage, here)) / len(here), 1) if here else 0,
                sla_hours=SLA_HOURS.get(stage),
            )
        )
    # Seules les recommandations tranchées comptent : « examen manuel » n'en est pas une.
    closed = [r for r in records if r.stage in ("approved", "disbursed", "rejected")]
    firm = [r for r in closed if r.decision != "manual_review"]
    agreed = sum((r.stage == "rejected") == (r.decision == "rejected") for r in firm)
    return Performance(
        stages=stages,
        closed=len(closed),
        agreement_rate=agreed / len(firm) if firm else None,
    )
