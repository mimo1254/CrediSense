import pytest
from pydantic import ValidationError

from app.schemas import CreditDecision, LoanApplication, RiskAssessment


def _valid_application(**overrides) -> LoanApplication:
    data = dict(
        application_id="APP-001",
        applicant_name="Test Client",
        applicant_age=35,
        monthly_income=3000.0,
        requested_amount=12000.0,
        term_months=24,
        loan_purpose="auto",
        employment_status="cdi",
    )
    data.update(overrides)
    return LoanApplication(**data)


def test_valid_application_defaults():
    app = _valid_application()
    assert app.application_id == "APP-001"
    assert app.existing_monthly_debt == 0.0
    assert app.prior_defaults == 0


def test_requested_amount_must_be_positive():
    with pytest.raises(ValidationError):
        _valid_application(requested_amount=0)


def test_age_lower_bound():
    with pytest.raises(ValidationError):
        _valid_application(applicant_age=17)


def test_invalid_purpose_rejected():
    with pytest.raises(ValidationError):
        _valid_application(loan_purpose="bateau")


def test_debt_to_income_computed():
    app = _valid_application(
        monthly_income=2000.0, requested_amount=24000.0, term_months=24, existing_monthly_debt=200.0
    )
    # mensualité = 24000/24 = 1000 ; (200 + 1000) / 2000 = 0.6
    assert app.estimated_installment == pytest.approx(1000.0)
    assert app.debt_to_income == pytest.approx(0.6)


def test_credit_decision_valid_and_invalid_enum():
    risk = RiskAssessment(risk_score=0.2, is_high_risk=False, model_used="ensemble")
    decision = CreditDecision(
        application_id="APP-001",
        decision="approved",
        confidence=0.8,
        report="Dossier sain.",
        risk_assessment=risk,
    )
    assert decision.decision == "approved"
    assert decision.rule_hits == []

    with pytest.raises(ValidationError):
        CreditDecision(
            application_id="APP-001",
            decision="maybe",  # valeur hors de DecisionType
            confidence=0.8,
            report="x",
            risk_assessment=risk,
        )


def test_risk_score_bounds():
    with pytest.raises(ValidationError):
        RiskAssessment(risk_score=1.5, is_high_risk=True, model_used="none")
