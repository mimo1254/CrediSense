"""Règles réglables, offre scellée et notifications."""
from pypdf import PdfReader
from io import BytesIO

from app import notifications
from tests.test_api import client  # noqa: F401
from tests.test_dossiers import _as, _move, _submit


def test_only_manager_saves_rules_and_backtest_writes_nothing(client):
    _submit(client, monthly_income=2000, savings_balance=0)
    change = {"changes": {"THIN_FILE": {"enabled": False, "weight": 0.4}}}
    result = client.post("/rules/backtest", json=change, headers=_as("analyst")).json()
    assert result["total"] == 1
    rules = client.get("/rules", headers=_as("analyst")).json()
    assert all(r["enabled"] for r in rules)
    assert client.put("/rules", json=change, headers=_as("analyst")).status_code == 403
    assert client.put("/rules", json=change, headers=_as("client")).status_code == 403
    assert client.put("/rules", json=change, headers=_as("manager")).status_code == 204
    rules = client.get("/rules", headers=_as("analyst")).json()
    assert [r["id"] for r in rules if not r["enabled"]] == ["THIN_FILE"]
    unknown = {"changes": {"NOPE": {"enabled": True, "weight": 1}}}
    assert client.put("/rules", json=unknown, headers=_as("manager")).status_code == 422
    preview = client.post("/rules/backtest", json={"changes": {}}, headers=_as("analyst")).json()
    assert preview["changed"] == []


def _approve(client):
    application_id = _submit(client, monthly_income=20000, savings_balance=50000)
    _move(client, application_id, "decision")
    reason = "Pièces vérifiées, décision motivée."
    assert _move(client, application_id, "approved", "manager", reason).status_code == 204
    return application_id


def test_offer_only_for_owner_after_approval_and_seal_verifies(client):
    application_id = _submit(client)
    url = f"/client/applications/{application_id}/offer.pdf"
    assert client.get(url, headers=_as("client", "alice")).status_code == 409

    approved = _approve(client)
    url = f"/client/applications/{approved}/offer.pdf"
    assert client.get(url, headers=_as("client", "bob")).status_code == 404
    response = client.get(url, headers=_as("client", "alice"))
    assert response.status_code == 200 and response.content.startswith(b"%PDF")
    text = PdfReader(BytesIO(response.content)).pages[0].extract_text()
    stamp = text.split("Sceau : ")[1].split()[0]

    good = client.get(f"/verify/{approved}?seal={stamp}").json()
    assert good["valid"] and good["term_months"] == 36 and "applicant_name" not in good
    forged = stamp[:-1] + ("0" if stamp[-1] != "0" else "1")
    assert client.get(f"/verify/{approved}?seal={forged}").json() == {
        "valid": False, "requested_amount": None, "term_months": None, "approved_on": None,
    }


def test_notifications_are_simulated_without_smtp_and_hide_risk(client, monkeypatch):
    def forbidden(*args):
        raise AssertionError("aucun envoi sans SMTP")

    monkeypatch.setattr(notifications, "_send", forbidden)
    headers = _as("client", "carol")
    from tests.test_api import _auth, _token
    from tests.test_dossiers import _request

    mail = _auth(_token(role="client", sub="carol", email="carol@example.com"))
    application_id = client.post("/client/applications", json=_request(), headers=mail).json()[
        "application_id"
    ]
    assert _move(client, application_id, "decision").status_code == 204
    sent = client.get(f"/dossiers/{application_id}", headers=_as("analyst")).json()
    assert [n["status"] for n in sent["notifications"]] == ["simulated"]
    assert client.get(f"/client/applications/{application_id}", headers=headers).status_code == 200
