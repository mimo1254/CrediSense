"""E-mails au demandeur. Sans SMTP configuré, ils sont enregistrés et marqués « simulés ».

Le corps ne contient jamais de donnée de risque : seulement l'étape ou le message.
"""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import DecisionRecord, NotificationRecord

logger = logging.getLogger(__name__)


def queue(session: Session, record: DecisionRecord, subject: str, body: str) -> None:
    """Ajoute à la boîte d'envoi, dans la même transaction que le changement."""
    if record.owner_email:
        session.add(
            NotificationRecord(
                application_id=record.application_id, recipient=record.owner_email,
                subject=subject[:200], body=body[:2000], status="pending",
            )
        )


def _send(message: EmailMessage, settings: Settings) -> None:
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        server.starttls(context=ssl.create_default_context())
        if settings.smtp_user:
            server.login(settings.smtp_user, settings.smtp_password or "")
        server.send_message(message)


def deliver(session: Session, settings: Settings) -> None:
    """À appeler après le commit : un envoi raté n'annule jamais l'action.

    shortcut: envoi dans la requête ; passer à une file si le volume grandit.
    """
    allowed = {a.strip().lower() for a in settings.notify_allowlist.split(",") if a.strip()}
    query = select(NotificationRecord).where(NotificationRecord.status == "pending")
    for item in session.scalars(query.limit(20)):
        if not settings.smtp_host:
            item.status = "simulated"
        elif allowed and item.recipient.lower() not in allowed:
            item.status = "blocked"
        else:
            message = EmailMessage()
            message["From"] = settings.smtp_from
            message["To"] = item.recipient
            message["Subject"] = item.subject
            message.set_content(item.body)
            try:
                _send(message, settings)
                item.status = "sent"
            except (OSError, smtplib.SMTPException) as exc:
                logger.warning("Envoi impossible : %s", type(exc).__name__)
                item.status = "failed"
    session.commit()
