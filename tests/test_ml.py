import numpy as np
import pytest

from app.ml.data_loader import load_training_data
from app.ml.dataset import generate_dataset
from app.ml.features import FEATURE_NAMES, application_to_vector
from app.ml.model import RiskModel
from app.ml.scorer import score_application
from app.schemas import LoanApplication, RiskAssessment


def _app(**overrides) -> LoanApplication:
    data = dict(
        application_id="T-1",
        applicant_name="Test",
        applicant_age=35,
        monthly_income=3000.0,
        requested_amount=12000.0,
        term_months=24,
        loan_purpose="auto",
        employment_status="cdi",
    )
    data.update(overrides)
    return LoanApplication(**data)


def test_feature_vector_matches_names():
    vec = application_to_vector(_app())
    assert len(vec) == len(FEATURE_NAMES)
    assert all(isinstance(v, float) for v in vec)


def test_scorer_bounds_and_ordering():
    safe = score_application(_app(monthly_income=5000, requested_amount=6000, term_months=36))
    risky = score_application(
        _app(
            monthly_income=1200, requested_amount=40000, term_months=12,
            employment_status="sans_emploi", prior_defaults=2,
        )
    )
    assert 0.0 <= safe.risk_score <= 1.0
    assert 0.0 <= risky.risk_score <= 1.0
    assert risky.risk_score > safe.risk_score
    assert risky.rule_hits               # au moins une règle déclenchée
    assert risky.rule_hits[0].evidence   # ... avec sa preuve


def test_model_fallback_without_training():
    assessment = RiskModel(model=None).predict(_app())
    assert isinstance(assessment, RiskAssessment)
    assert assessment.model_used == "none"
    assert 0.0 <= assessment.risk_score <= 1.0
    assert assessment.feature_contributions   # explicabilité présente


def test_synthetic_dataset_has_both_classes():
    X, y, names = generate_dataset(n=800, seed=7)
    assert X.shape == (800, len(FEATURE_NAMES))
    assert set(np.unique(y)) == {0, 1}
    assert names == list(FEATURE_NAMES)


def test_trained_model_predicts_and_explains():
    X, y, names = generate_dataset(n=800, seed=1)
    rm = RiskModel.train(X, y, names)
    assessment = rm.predict(
        _app(
            monthly_income=1000, requested_amount=50000,
            employment_status="sans_emploi", prior_defaults=3,
        )
    )
    assert assessment.model_used == "gradient_boosting"
    assert 0.0 <= assessment.risk_score <= 1.0
    assert assessment.feature_contributions
    assert len(assessment.feature_contributions) >= 1


@pytest.mark.parametrize("existing_debt, savings", [(0, 6000), (0, 0), (500, 6000)])
def test_trained_model_rates_clean_profiles_low(trained_model, existing_debt, savings):
    clean = _app(
        monthly_income=5000, requested_amount=6000, term_months=36, months_employed=48,
        existing_monthly_debt=existing_debt, savings_balance=savings,
        open_credit_lines=2 if existing_debt else 0,
    )
    assert trained_model.predict(clean).risk_score < 0.25


def test_trained_model_rates_risky_profile_high(trained_model):
    risky = _app(
        monthly_income=1200, requested_amount=18000, term_months=12,
        employment_status="sans_emploi", prior_defaults=2,
    )
    assert trained_model.predict(risky).risk_score > 0.7


@pytest.fixture(scope="module")
def trained_model():
    """Même jeu que `python -m app.ml.train` (données synthétiques)."""
    X, y, names = generate_dataset()
    return RiskModel.train(X, y, names)


def test_loader_falls_back_to_synthetic(tmp_path):
    missing = str(tmp_path / "nope.csv")
    X, y, names, source = load_training_data(csv_path=missing, n_synthetic=300, seed=3)
    assert source == "synthetic"
    assert X.shape == (300, len(FEATURE_NAMES))
    assert names == list(FEATURE_NAMES)
