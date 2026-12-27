"""Tests API et sécurité. Base temporaire créée par la migration, sans Ollama."""
import time
from pathlib import Path
from types import SimpleNamespace

import jwt
import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.models import Base
from app.db.session import build_engine
from app.main import create_app
from app.ml.model import RiskModel

SECRET = "test-only-secret-" + "x" * 32
ROOT = Path(__file__).resolve().parents[1]


def _token(role="analyst", secret=SECRET, algorithm="HS256", **claims):
    payload = {
        "sub": "user-1",
        "aud": "authenticated",
        "exp": int(time.time()) + 300,
        "app_metadata": {"role": role},
        **claims,
    }
    payload = {k: v for k, v in payload.items() if v is not None}
    return jwt.encode(payload, secret, algorithm=algorithm)


def _auth(token=None):
    return {"Authorization": f"Bearer {token or _token()}"}


def _payload(**overrides):
    application = dict(
        application_id="API-1",
        applicant_name="Test",
        applicant_age=35,
        monthly_income=5000,
        requested_amount=6000,
        term_months=36,
        loan_purpose="auto",
        employment_status="cdi",
    )
    application.update(overrides)
    return {"application": application}


def _settings(tmp_path, **overrides):
    values = dict(
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        supabase_jwt_secret=SECRET,
        supabase_url=None,
        ollama_model=None,
    )
    values.update(overrides)
    return Settings(_env_file=None, **values)


def _migrate(url):
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


@pytest.fixture
def client(tmp_path):
    settings = _settings(tmp_path)
    _migrate(settings.database_url)
    app = create_app(settings)
    with TestClient(app) as test_client:
        # Indépendant du modèle entraîné présent (ou non) sur la machine.
        app.state.model = RiskModel(model=None)
        yield test_client


def test_migration_matches_models(tmp_path):
    url = f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    _migrate(url)
    engine = build_engine(url)
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    engine.dispose()


def test_create_read_and_list(client):
    created = client.post("/applications/analyze", json=_payload(), headers=_auth())
    assert created.status_code == 201
    decision = created.json()["decision"]

    read = client.get("/applications/API-1", headers=_auth())
    assert read.json()["decision"] == decision

    listed = client.get("/applications", headers=_auth()).json()
    assert [row["application_id"] for row in listed] == ["API-1"]
    assert "applicant_name" not in listed[0]


def test_duplicate_is_409_and_unknown_is_404(client):
    client.post("/applications/analyze", json=_payload(), headers=_auth())
    again = client.post("/applications/analyze", json=_payload(), headers=_auth())
    assert again.status_code == 409
    assert client.get("/applications/NOPE", headers=_auth()).status_code == 404


@pytest.mark.parametrize(
    "method, url",
    [("post", "/applications/analyze"), ("get", "/applications"), ("get", "/applications/API-1")],
)
def test_every_endpoint_requires_a_token(client, method, url):
    assert client.request(method, url, json=_payload()).status_code == 401


@pytest.mark.parametrize(
    "token",
    [
        "pas-un-token",
        _token(secret="y" * 48),
        _token(exp=1),
        _token(aud="anon"),
        _token(sub=None),
        jwt.encode({"sub": "a", "aud": "authenticated"}, "", algorithm="none"),
    ],
    ids=["malforme", "mauvaise-signature", "expire", "mauvaise-audience", "sans-sub", "alg-none"],
)
def test_invalid_tokens_are_rejected(client, token):
    assert client.get("/applications", headers=_auth(token)).status_code == 401


@pytest.mark.parametrize(
    "token",
    [
        _token(role="client"),
        _token(app_metadata={}),
        _token(app_metadata=None, user_metadata={"role": "admin"}),
        _token(app_metadata=None, role="admin"),
        _token(app_metadata={"role": ["admin"]}),
    ],
    ids=["role-client", "sans-role", "user-metadata", "claim-racine", "role-liste"],
)
def test_role_denied_by_default(client, token):
    assert client.get("/applications", headers=_auth(token)).status_code == 403


def test_wrong_issuer_is_rejected(tmp_path):
    settings = _settings(tmp_path, supabase_url="https://example.supabase.co")
    _migrate(settings.database_url)
    with TestClient(create_app(settings)) as c:
        bad = c.get("/applications", headers=_auth(_token(iss="https://evil.test/auth/v1")))
        good = c.get(
            "/applications",
            headers=_auth(_token(iss="https://example.supabase.co/auth/v1")),
        )
    assert (bad.status_code, good.status_code) == (401, 200)


@pytest.mark.parametrize("secret", [None, "court"])
def test_missing_or_weak_secret_closes_the_api(tmp_path, secret):
    settings = _settings(tmp_path, supabase_jwt_secret=secret)
    _migrate(settings.database_url)
    with TestClient(create_app(settings)) as c:
        assert c.get("/applications", headers=_auth()).status_code == 503
        assert c.get("/health").status_code == 200


@pytest.mark.parametrize(
    "overrides",
    [
        {"application_id": "a\nb"},
        {"applicant_name": "x" * 121},
        {"requested_amount": 1e12},
        {"monthly_income": 1e-300},
        {"role": "admin"},
    ],
)
def test_bad_input_is_422_without_echoing_values(client, overrides):
    res = client.post("/applications/analyze", json=_payload(**overrides), headers=_auth())
    assert res.status_code == 422
    assert all(set(error) == {"loc", "msg"} for error in res.json()["detail"])


def test_nan_is_rejected_cleanly(client):
    body = (
        '{"application": {"application_id": "N-1", "applicant_name": "T", "applicant_age": 30,'
        ' "monthly_income": NaN, "requested_amount": 1000, "term_months": 12,'
        ' "loan_purpose": "auto", "employment_status": "cdi"}}'
    )
    headers = {**_auth(), "Content-Type": "application/json"}
    assert client.post("/applications/analyze", content=body, headers=headers).status_code == 422


def test_oversized_body_is_413(client):
    headers = {**_auth(), "Content-Type": "application/json"}
    res = client.post("/applications/analyze", content="x" * 70_000, headers=headers)
    assert res.status_code == 413


def test_security_headers_and_cors(client):
    res = client.get("/health", headers={"Origin": "https://evil.test"})
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["Cache-Control"] == "no-store"
    assert "access-control-allow-origin" not in res.headers


def test_docs_disabled_in_production(tmp_path):
    with TestClient(create_app(_settings(tmp_path, app_env="production"))) as c:
        assert c.get("/docs").status_code == 404
        assert c.get("/openapi.json").status_code == 404


def test_write_rate_limit(tmp_path):
    settings = _settings(tmp_path, rate_limit_per_minute=2)
    _migrate(settings.database_url)
    with TestClient(create_app(settings)) as c:
        codes = [
            c.post(
                "/applications/analyze",
                json=_payload(application_id=f"R-{i}"),
                headers=_auth(),
            ).status_code
            for i in range(3)
        ]
        assert codes == [201, 201, 429]
        assert c.get("/applications", headers=_auth()).status_code == 200


@pytest.mark.parametrize("signed_by_project, expected", [(True, 200), (False, 401)])
def test_asymmetric_tokens_use_project_keys(tmp_path, monkeypatch, signed_by_project, expected):
    project_key = ec.generate_private_key(ec.SECP256R1())
    signer = project_key if signed_by_project else ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(
        jwt.PyJWKClient,
        "get_signing_key_from_jwt",
        lambda self, token: SimpleNamespace(key=project_key.public_key()),
    )
    url = "https://example.supabase.co"
    settings = _settings(tmp_path, supabase_url=url, supabase_jwt_secret=None)
    _migrate(settings.database_url)
    token = _token(secret=signer, algorithm="ES256", iss=f"{url}/auth/v1")
    with TestClient(create_app(settings)) as c:
        assert c.get("/applications", headers=_auth(token)).status_code == expected
        assert c.get("/applications", headers=_auth(_token())).status_code == 401


def test_stats_and_list_filters(client):
    empty = client.get("/stats", headers=_auth()).json()
    assert (empty["total"], empty["average_risk"]) == (0, 0.0)
    for application_id in ("AB_1", "ABX1"):
        body = _payload(application_id=application_id)
        client.post("/applications/analyze", json=body, headers=_auth())

    stats = client.get("/stats", headers=_auth()).json()
    assert stats["total"] == 2 == sum(stats["risk_histogram"])
    assert sum(stats["by_decision"].values()) == 2

    def ids(query):
        rows = client.get(f"/applications{query}", headers=_auth()).json()
        return [row["application_id"] for row in rows]

    assert ids("?q=B_") == ["AB_1"]  # "_" est pris au pied de la lettre
    assert ids("?decision=rejected") == []
    assert client.get("/applications?q=%25", headers=_auth()).status_code == 422
    assert client.get("/stats").status_code == 401


def test_rules_catalogue_and_preview(client):
    rules = client.get("/rules", headers=_auth()).json()
    assert len(rules) == 9 and all(rule["condition"] for rule in rules)

    body = _payload(prior_defaults=3)
    hits = client.post("/rules/preview", json=body, headers=_auth()).json()
    assert "DEFAULTS_SEVERE" in {hit["id"] for hit in hits}
    assert client.get("/stats", headers=_auth()).json()["total"] == 0  # rien d'enregistré
    assert client.get("/rules").status_code == 401
    assert client.post("/rules/preview", json=body).status_code == 401
