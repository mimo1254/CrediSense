"""État partagé entre les nœuds du graphe de décision."""
from __future__ import annotations

from typing import TypedDict

from app.assessment import Assessment
from app.schemas import CreditDecision, DecisionType, LoanApplication


class DecisionState(TypedDict, total=False):
    application: LoanApplication   # entrée
    assessment: Assessment         # nœud assess : ML + règles + fusion
    decision: DecisionType         # nœud decide : verdict déterministe
    result: CreditDecision         # nœud report : sortie finale
