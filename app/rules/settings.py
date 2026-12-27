"""Réglages enregistrés par un responsable, appliqués par-dessus les règles du code."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import RuleSettingRecord
from app.rules.engine import Overrides


def load_overrides(session: Session) -> Overrides:
    return {r.rule_id: (r.enabled, r.weight) for r in session.scalars(select(RuleSettingRecord))}
