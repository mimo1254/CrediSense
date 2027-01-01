"""Agent enquêteur : repli, garde-fous et route."""
from app.agents import investigator
from app.agents.tools import CaseFile, TOOLS
from app.config import Settings
from app.schemas import LoanApplication
from tests.test_api import client  # noqa: F401
from tests.test_dossiers import _as, _submit


def _case(**extra) -> CaseFile:
    application = LoanApplication(
        application_id="T-1", applicant_name="Nom Secret", applicant_age=30, monthly_income=2000,
        requested_amount=10000, term_months=24, loan_purpose="auto", employment_status="cdi",
    )
    base = dict(application=application, risk_score=0.5, contributions={}, model_used="none",
                rule_hits=[], documents_checked=0, document_signals=[], links=[(1, "téléphone")],
                similar={})
    return CaseFile(**{**base, **extra})


def _settings():
    return Settings(ollama_model="test-model", _env_file=None)


def _fake(monkeypatch, choices, summary, seen=None):
    script = iter(choices)

    def ask(system, user, schema, settings):
        if seen is not None:
            seen.append(user)
        if schema is investigator.Choice:
            return investigator.Choice(tool=next(script), reason="parce que")
        return investigator.Synthesis(summary=summary, questions=["Pouvez-vous préciser ?"])

    monkeypatch.setattr(investigator, "ask", ask)


def test_without_llm_every_tool_runs_and_questions_come_from_findings():
    result = investigator.investigate(_case(), True, Settings(ollama_model=None, _env_file=None))
    assert result.mode == "rules"
    assert [s.tool for s in result.steps] == list(TOOLS)
    assert "fiche de paie" in " ".join(result.questions)


def test_llm_chooses_tools_but_cannot_skip_mandatory_ones(monkeypatch):
    seen: list[str] = []
    _fake(monkeypatch, ["budget", "finish", "finish", "finish"],
          "Deux points restent à vérifier sur ce dossier.", seen)
    result = investigator.investigate(_case(), True, _settings())
    assert result.mode == "llm"
    assert [(s.tool, s.chosen_by) for s in result.steps] == [
        ("budget", "llm"), ("fiche_de_paie", "rules"), ("reseau", "rules")]
    assert "Nom Secret" not in " ".join(seen) and "T-1" not in " ".join(seen)


def test_invented_number_is_rejected(monkeypatch):
    _fake(monkeypatch, ["finish"] * 5, "Le demandeur gagne 98765 DT par mois, tout va bien.")
    result = investigator.investigate(_case(), True, _settings())
    assert result.mode == "rules" and "98765" not in result.summary


def test_echoed_instructions_are_rejected(monkeypatch):
    _fake(monkeypatch, ["finish"] * 5, investigator._WRITE)
    assert investigator.investigate(_case(), True, _settings()).mode == "rules"


def test_llm_failure_falls_back(monkeypatch):
    def broken(*args):
        raise ValueError("panne")

    monkeypatch.setattr(investigator, "ask", broken)
    result = investigator.investigate(_case(), True, _settings())
    assert result.mode == "rules" and len(result.steps) == len(TOOLS)


def test_clear_case_does_not_call_llm(monkeypatch):
    monkeypatch.setattr(investigator, "ask", lambda *a: (_ for _ in ()).throw(AssertionError()))
    assert investigator.investigate(_case(), False, _settings()).mode == "rules"


def test_route_is_staff_only_and_result_is_kept(client):
    application_id = _submit(client)
    url = f"/dossiers/{application_id}/investigation"
    assert client.post(url, headers=_as("client", "alice")).status_code == 403
    assert client.post(url).status_code == 401
    assert client.post(url, headers=_as("analyst")).status_code == 200
    dossier = client.get(f"/dossiers/{application_id}", headers=_as("analyst")).json()
    assert dossier["investigation"]["findings"]
    view = client.get(f"/client/applications/{application_id}", headers=_as("client", "alice")).text
    assert "investigation" not in view and "Enquête" not in view
