"""Pipeline de décision : assess -> decide -> report (LangGraph)."""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.agents.report import write_report
from app.agents.state import DecisionState
from app.assessment import assess_application
from app.config import Settings, get_settings
from app.ml.model import RiskModel
from app.rules.engine import Overrides
from app.schemas import CreditDecision, DecisionType, LoanApplication

REJECT_THRESHOLD = 0.70
REVIEW_THRESHOLD = 0.40


def decide(fused_score: float, has_knockout: bool) -> DecisionType:
    """Verdict déterministe : aucun LLM n'intervient ici."""
    if fused_score >= REJECT_THRESHOLD:
        return "rejected"
    if fused_score >= REVIEW_THRESHOLD or has_knockout:
        return "manual_review"
    return "approved"


def _confidence(decision: DecisionType, fused_score: float) -> float:
    """Indication simple, non calibrée : éloignement du risque par rapport au verdict."""
    if decision == "approved":
        return round(1.0 - fused_score, 4)
    if decision == "rejected":
        return round(fused_score, 4)
    return 0.5


def build_graph(model: RiskModel, settings: Settings, overrides: Overrides | None = None):
    def assess_node(state: DecisionState) -> DecisionState:
        return {"assessment": assess_application(state["application"], model, overrides)}

    def decide_node(state: DecisionState) -> DecisionState:
        fusion = state["assessment"].fusion
        return {"decision": decide(fusion.fused_score, fusion.has_knockout)}

    def report_node(state: DecisionState) -> DecisionState:
        a, decision = state["assessment"], state["decision"]
        report, degraded = write_report(decision, a, settings)
        return {
            "result": CreditDecision(
                application_id=state["application"].application_id,
                decision=decision,
                confidence=_confidence(decision, a.fusion.fused_score),
                report=report,
                risk_assessment=a.risk,
                reasons=[a.fusion.explanation, *a.rules.reasons],
                rule_hits=a.rules.rule_hits,
                degraded=degraded,
            )
        }

    graph = StateGraph(DecisionState)
    graph.add_node("assess", assess_node)
    graph.add_node("decide", decide_node)
    graph.add_node("report", report_node)
    graph.add_edge(START, "assess")
    graph.add_edge("assess", "decide")
    graph.add_edge("decide", "report")
    graph.add_edge("report", END)
    return graph.compile()


def analyze_application(
    application: LoanApplication,
    model: RiskModel | None = None,
    settings: Settings | None = None,
    overrides: Overrides | None = None,
) -> CreditDecision:
    pipeline = build_graph(model or RiskModel.load(), settings or get_settings(), overrides)
    return pipeline.invoke({"application": application})["result"]
