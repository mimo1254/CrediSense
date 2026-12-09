import pytest

from app.assessment import assess_application
from app.ml.model import RiskModel
from app.rules.engine import evaluate_rules
from app.rules.fusion import fuse
from app.schemas import LoanApplication


def _app(**overrides) -> LoanApplication:
    data = dict(
        application_id="R-1",
        applicant_name="Test",
        applicant_age=35,
        monthly_income=5000.0,
        requested_amount=6000.0,
        term_months=36,
        loan_purpose="auto",
        employment_status="cdi",
        open_credit_lines=2,
        savings_balance=6000.0,
    )
    data.update(overrides)
    return LoanApplication(**data)


# --- moteur de règles --------------------------------------------------------
def test_clean_application_triggers_no_rule():
    res = evaluate_rules(_app())
    assert res.rule_hits == []
    assert res.has_knockout is False
    assert res.rule_score < 0.2


def test_knockout_on_excessive_dti():
    # mensualité = 60000/12 = 5000 ; DTI = 5000/5000 = 100% > 70% -> knockout
    res = evaluate_rules(_app(requested_amount=60000.0, term_months=12))
    assert res.has_knockout is True
    assert res.rule_score >= 0.9
    knockouts = [h for h in res.rule_hits if h.severity == "knockout"]
    assert knockouts
    assert knockouts[0].evidence  # la preuve est présente


def test_knockout_on_severe_defaults():
    res = evaluate_rules(_app(prior_defaults=3))
    assert res.has_knockout is True
    assert any(h.id == "DEFAULTS_SEVERE" for h in res.rule_hits)


def test_rule_hits_carry_evidence_and_severity():
    res = evaluate_rules(_app(prior_defaults=1))
    assert res.rule_hits
    hit = res.rule_hits[0]
    assert hit.evidence
    assert hit.severity in ("info", "warn", "knockout")


# --- fusion ------------------------------------------------------------------
def test_fusion_bounds():
    assert fuse(0.0, 0.0).fused_score == 0.0
    assert fuse(1.0, 0.0).fused_score == 1.0
    assert fuse(0.5, 0.5).fused_score == 0.75


def test_fusion_is_at_least_each_component_and_monotonic():
    base = fuse(0.5, 0.5).fused_score
    assert fuse(0.6, 0.5).fused_score > base
    assert fuse(0.5, 0.6).fused_score > base
    f = fuse(0.3, 0.4)
    assert f.fused_score >= f.ml_score
    assert f.fused_score >= f.rule_score


def test_fusion_clamps_out_of_range():
    f = fuse(1.5, -0.2)
    assert 0.0 <= f.fused_score <= 1.0
    assert f.ml_score == 1.0
    assert f.rule_score == 0.0


def test_fusion_passes_knockout_flag():
    f = fuse(0.1, 0.9, has_knockout=True)
    assert f.has_knockout is True
    assert "knockout" in f.explanation.lower()


# --- intégration ML + règles + fusion ---------------------------------------
def test_assess_application_without_model_is_consistent():
    model = RiskModel(model=None)  # repli déterministe (pas de modèle entraîné)
    result = assess_application(_app(prior_defaults=3, requested_amount=60000, term_months=12), model)
    assert result.risk.model_used == "none"
    assert result.rules.has_knockout is True
    assert 0.0 <= result.fusion.fused_score <= 1.0
    assert result.fusion.fused_score >= result.risk.risk_score
    assert result.fusion.fused_score >= result.rules.rule_score
