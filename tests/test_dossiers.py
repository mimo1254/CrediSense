"""Cycle de vie, espace client (cloisonnement), réseau et mesures."""
from tests.test_api import _auth, _payload, _token, client  # noqa: F401
from tests.test_documents import payslip


def _as(role, sub="user-1"):
    return _auth(_token(role=role, sub=sub))


def _request(**overrides):
    body = dict(_payload()["application"])
    del body["application_id"]
    return {**body, "contact": {"phone": "+216 20 000 000"}, **overrides}


def _submit(client, sub="alice", **overrides):
    response = client.post("/client/applications", json=_request(**overrides),
                           headers=_as("client", sub))
    assert response.status_code == 201, response.text
    return response.json()["application_id"]


def _move(client, application_id, to, role="analyst", comment=""):
    return client.post(f"/dossiers/{application_id}/transition",
                       json={"to": to, "comment": comment}, headers=_as(role))


def test_client_sees_only_own_dossier_and_no_risk_data(client):
    application_id = _submit(client)
    url = f"/client/applications/{application_id}"
    mine = client.get(url, headers=_as("client", "alice")).json()
    assert mine["stage"] == "verification"
    assert not {"decision", "risk_score", "rule_hits", "links"} & mine.keys()
    assert [e["kind"] for e in mine["events"]] == ["created"]  # analyse non visible
    assert mine["events"][0]["created_at"].endswith("Z")  # fuseau explicite

    assert client.get(url, headers=_as("client", "bob")).status_code == 404
    assert client.get("/client/applications", headers=_as("client", "bob")).json() == []
    for path in ("/dossiers", "/stats", "/applications", "/network", "/performance", "/rules"):
        assert client.get(path, headers=_as("client", "alice")).status_code == 403, path
    assert client.get("/client/applications", headers=_as("analyst")).status_code == 403
    assert client.get("/me", headers=_as("client")).json() == {"role": "client"}


def test_client_cannot_set_id_or_role_fields(client):
    for extra in ({"application_id": "X"}, {"stage": "approved"}, {"owner": "bob"}):
        response = client.post("/client/applications", json=_request(**extra),
                               headers=_as("client"))
        assert response.status_code == 422, extra


def test_client_upload_hides_signals(client):
    application_id = _submit(client)
    files = {"file": ("fiche.pdf", payslip(net="1 000,00"), "application/pdf")}
    response = client.post(f"/client/applications/{application_id}/documents", files=files,
                           headers=_as("client", "alice"))
    assert response.status_code == 201 and response.json()["documents"] == 1
    assert "signals" not in response.text
    staff = client.get(f"/dossiers/{application_id}", headers=_as("analyst")).json()
    assert any(h["id"] == "DOC_INCOME_MISMATCH" for h in staff["decision"]["rule_hits"])


def test_transitions_follow_roles_and_need_a_reason(client):
    application_id = _submit(client, requested_amount=60000, monthly_income=9000)
    assert _move(client, application_id, "approved").status_code == 409  # étape sautée
    assert _move(client, application_id, "decision").status_code == 204
    dossier = client.get(f"/dossiers/{application_id}", headers=_as("analyst")).json()
    assert dossier["next_stages"][0] == "committee"  # gros montant
    reason = "Revenus vérifiés avec le service paie"
    assert _move(client, application_id, "committee", comment=reason).status_code == 204
    assert _move(client, application_id, "approved", comment=reason).status_code == 409
    assert _move(client, application_id, "approved", "manager", reason).status_code == 204
    assert _move(client, application_id, "disbursed", "manager").status_code == 204
    events = client.get(f"/client/applications/{application_id}",
                        headers=_as("client", "alice")).json()["events"]
    assert reason not in str(events)  # commentaire interne


def test_rejection_against_recommendation_requires_comment(client):
    application_id = _submit(client, monthly_income=20000, savings_balance=50000)
    _move(client, application_id, "decision")
    dossier = client.get(f"/dossiers/{application_id}", headers=_as("analyst")).json()
    target = dossier["comment_required"][0]
    assert _move(client, application_id, target).status_code == 422


def test_network_links_shared_phone_and_performance(client):
    first, second = _submit(client, "alice"), _submit(client, "bob")
    groups = client.get("/network", headers=_as("analyst")).json()["groups"]
    assert groups == [{"kind": "téléphone", "applications": sorted([first, second])}]
    cards = client.get("/dossiers", headers=_as("manager")).json()
    assert {c["links"] for c in cards} == {1}
    performance = client.get("/performance", headers=_as("manager")).json()
    assert performance["stages"][0]["count"] == 2 and performance["agreement_rate"] is None


def _ask(client, application_id, questions, role="analyst"):
    return client.post(f"/dossiers/{application_id}/questions", json={"questions": questions},
                       headers=_as(role, "staff-1"))


def _view(client, application_id, sub="alice"):
    return client.get(f"/client/applications/{application_id}", headers=_as("client", sub)).json()


def test_questions_reach_the_client_until_answered(client):
    application_id = _submit(client)
    assert _view(client, application_id)["awaiting_reply"] is False

    sent = _ask(client, application_id, ["Avez-vous d'autres revenus ?", "Depuis quand ?"])
    assert sent.status_code == 204, sent.text
    view = _view(client, application_id)
    assert view["awaiting_reply"] is True
    assert view["events"][-1]["kind"] == "questions"
    assert "1. Avez-vous d'autres revenus ?\n2. Depuis quand ?" in view["events"][-1]["text"]

    client.post(f"/client/applications/{application_id}/messages", json={"text": "Non."},
                headers=_as("client", "alice"))
    assert _view(client, application_id)["awaiting_reply"] is False


def test_questions_are_staff_only_bounded_and_refused_on_closed_files(client):
    application_id = _submit(client)
    question = ["Avez-vous d'autres revenus ?"]
    assert _ask(client, application_id, question, role="client").status_code == 403
    for invalid in ([], ["  "], question * 6, ["x" * 301]):
        assert _ask(client, application_id, invalid).status_code == 422, invalid
    assert _ask(client, "CS-INCONNU", question).status_code == 404
    _move(client, application_id, "decision")
    _move(client, application_id, "rejected", comment="Revenus non justifiés.")
    assert _ask(client, application_id, question).status_code == 409
