from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_ok():
    res = client.get("/health")
    assert res.status_code == 200

    body = res.json()
    assert body["status"] == "ok"
    # L'app répond même sans clé API ni auth configurées (dégradation gracieuse).
    assert body["llm_configured"] is False
    assert body["auth_configured"] is False
