"""Cycle de vie : vues du personnel (analyste, responsable)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select

from app import notifications
from app.api.applications import ApplicationId, SessionDep, _find
from app.auth import AnalystDep, UserDep, limit_writes, require_analyst
from app.db.models import DecisionRecord, DocumentRecord, NotificationRecord
from app.agents.findings import Investigation
from app.dossiers import investigation, service
from app.dossiers.schemas import (
    Dossier,
    DossierCard,
    MessageRequest,
    Network,
    Performance,
    QuestionsRequest,
    TransitionRequest,
)

router = APIRouter(dependencies=[Depends(require_analyst)])
me_router = APIRouter()


@me_router.get("/me")
def me(user: UserDep) -> dict[str, str]:
    return {"role": user.role}


def _record(session: SessionDep, application_id: str) -> DecisionRecord:
    record = _find(session, application_id)
    if record is None:
        raise HTTPException(404, "Demande introuvable")
    return record


@router.get("/dossiers")
def list_dossiers(session: SessionDep) -> list[DossierCard]:
    links = service.links_by_application(session)
    query = select(DecisionRecord).order_by(DecisionRecord.id.desc()).limit(200)
    return [
        service.card(r, len(links.get(r.application_id, []))) for r in session.scalars(query)
    ]


@router.get("/dossiers/{application_id}")
def read_dossier(application_id: ApplicationId, session: SessionDep, user: AnalystDep) -> Dossier:
    record = _record(session, application_id)
    links = service.links_by_application(session).get(application_id, [])
    documents = session.scalars(
        select(DocumentRecord.id).where(DocumentRecord.application_id == application_id)
    ).all()
    targets = service.next_stages(record, user.role)
    return Dossier(
        application_id=application_id,
        applicant_name=record.application["applicant_name"],
        requested_amount=record.application["requested_amount"],
        term_months=record.application["term_months"],
        monthly_income=record.application["monthly_income"],
        stage=record.stage,
        decision=record.result,
        events=service.events(session, application_id),
        links=links,
        next_stages=targets,
        comment_required=service.comment_required(record, targets),
        copilot=service.copilot(record, len(documents), links),
        investigation=record.investigation,
        notifications=list(session.scalars(
            select(NotificationRecord)
            .where(NotificationRecord.application_id == application_id)
            .order_by(NotificationRecord.id)
        )),
    )


@router.post(
    "/dossiers/{application_id}/transition", status_code=204, dependencies=[Depends(limit_writes)]
)
def move(
    application_id: ApplicationId, payload: TransitionRequest, session: SessionDep,
    user: AnalystDep, request: Request,
) -> None:
    record = _record(session, application_id)
    try:
        service.transition(session, record, payload.to, payload.comment, user.sub, user.role)
    except service.TransitionError as exc:
        raise HTTPException(exc.status, str(exc)) from None
    session.commit()
    notifications.deliver(session, request.app.state.settings)


@router.post(
    "/dossiers/{application_id}/messages", status_code=204, dependencies=[Depends(limit_writes)]
)
def post_message(
    application_id: ApplicationId, payload: MessageRequest, session: SessionDep, user: AnalystDep,
    request: Request,
) -> None:
    record = _record(session, application_id)
    if payload.visible_to_client:
        notifications.queue(
            session, record, f"Nouveau message sur la demande {application_id}",
            "Un message vous attend dans votre espace.\n\nCrediSense (démonstration)",
        )
    service.log(session, application_id, user.sub, user.role, "message", payload.text,
                visible=payload.visible_to_client)
    session.commit()
    notifications.deliver(session, request.app.state.settings)


@router.post(
    "/dossiers/{application_id}/questions", status_code=204, dependencies=[Depends(limit_writes)]
)
def send_questions(
    application_id: ApplicationId, payload: QuestionsRequest, session: SessionDep,
    user: AnalystDep, request: Request,
) -> None:
    record = _record(session, application_id)
    if record.stage in service.CLOSED_STAGES:
        raise HTTPException(409, "Dossier clos")
    numbered = "\n".join(f"{i}. {q}" for i, q in enumerate(payload.questions, 1))
    service.log(session, application_id, user.sub, user.role, "questions",
                f"Questions sur votre demande :\n{numbered}", visible=True)
    notifications.queue(
        session, record, f"Des questions sur votre demande {application_id}",
        "Des questions attendent votre réponse dans votre espace.\n\nCrediSense (démonstration)",
    )
    session.commit()
    notifications.deliver(session, request.app.state.settings)


@router.post("/dossiers/{application_id}/investigation", dependencies=[Depends(limit_writes)])
def run_investigation(
    application_id: ApplicationId, session: SessionDep, user: AnalystDep, request: Request
) -> Investigation:
    record = _record(session, application_id)
    if record.stage in service.CLOSED_STAGES:
        raise HTTPException(409, "Dossier clos")
    result = investigation.run(session, record, request.app.state.settings)
    record.investigation = result.model_dump()
    service.log(session, application_id, user.sub, user.role, "enquete",
                f"Enquête lancée ({'modèle de langage' if result.mode == 'llm' else 'règles'})",
                visible=False)
    session.commit()
    return result


@router.get("/network")
def network(session: SessionDep) -> Network:
    return Network(
        groups=[{"kind": kind, "applications": ids} for kind, ids in service.shared_groups(session)]
    )


@router.get("/performance")
def performance(session: SessionDep) -> Performance:
    return service.performance(session)
