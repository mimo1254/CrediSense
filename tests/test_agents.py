"""Tests du pipeline de décision. Aucun appel réseau : Ollama est désactivé ou simulé."""
import httpx
import pytest

from app.agents.graph import analyze_application, decide
from app.config import Settings
from app.ml.model import RiskModel
from app.schemas import LoanApplication

NO_LLM = Settings(_env_file=None, ollama_model=None)
WITH_LLM = Settings(_env_file=None, ollama_model="test-model")


def _app(**overrides) -> LoanApplication:
    data = dict(
        application_id="G-1",
        applicant_name="Nom Secret",
        applicant_age=35,
        monthly_income=5000.0,
        requested_amount=6000.0,
        term_months=36,
        loan_purpose="auto",
        employment_status="cdi",
        months_employed=48,
        open_credit_lines=2,
        savings_balance=6000.0,
    )
    data.update(overrides)
    return LoanApplication(**data)


def _run(application, settings=NO_LLM):
    return analyze_application(application, model=RiskModel(model=None), settings=settings)


def _fake_post(content, seen=None):
    def post(url, json, timeout):
        if seen is not None:
            seen.update(json)
        return httpx.Response(
            200, json={"message": {"content": content}}, request=httpx.Request("POST", url)
        )

    return post


@pytest.mark.parametrize(
    "score, knockout, expected",
    [
        (0.0, False, "approved"),
        (0.39, False, "approved"),
        (0.40, False, "manual_review"),
        (0.69, False, "manual_review"),
        (0.70, False, "rejected"),
        (0.10, True, "manual_review"),
    ],
)
def test_decide_thresholds(score, knockout, expected):
    assert decide(score, knockout) == expected


def test_clean_application_is_approved_without_llm():
    res = _run(_app())
    assert res.decision == "approved"
    assert res.degraded is True
    assert res.report
    assert res.risk_assessment.model_used == "none"


def test_knockout_is_rejected_with_evidence():
    res = _run(_app(prior_defaults=3))
    assert res.decision == "rejected"
    assert res.rule_hits
    assert res.rule_hits[0].evidence in res.report


def test_llm_report_is_used_and_cannot_change_decision(monkeypatch):
    seen = {}
    text = '{"report": "Le LLM affirme que la demande est refusée sans raison."}'
    monkeypatch.setattr(httpx, "post", _fake_post(text, seen))
    res = _run(_app(), WITH_LLM)
    assert res.degraded is False
    assert res.report.startswith("Le LLM")
    assert res.decision == "approved"
    assert "Nom Secret" not in str(seen)


def test_invalid_llm_output_falls_back(monkeypatch):
    monkeypatch.setattr(httpx, "post", _fake_post("pas du JSON"))
    res = _run(_app(), WITH_LLM)
    assert res.degraded is True
    assert res.report


def test_unreachable_ollama_falls_back(monkeypatch):
    def post(*args, **kwargs):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "post", post)
    res = _run(_app(), WITH_LLM)
    assert res.degraded is True
