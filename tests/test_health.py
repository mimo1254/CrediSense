"""Sonde /health : base temporaire, indépendante du fichier .env local."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

ROOT = Path(__file__).resolve().parents[1]


def _settings(tmp_path):
    return Settings(
        _env_file=None,
        database_url=f"sqlite:///{(tmp_path / 'health.db').as_posix()}",
        supabase_jwt_secret=None,
        ollama_model=None,
    )


def test_health_ok(tmp_path):
    settings = _settings(tmp_path)
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(config, "head")

    with TestClient(create_app(settings)) as client:
        res = client.get("/health")

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database_ready"] is True
    # L'app répond même sans LLM ni auth configurés (dégradation gracieuse).
    assert body["llm_configured"] is False
    assert body["auth_configured"] is False


def test_health_503_without_migration(tmp_path):
    with TestClient(create_app(_settings(tmp_path))) as client:
        res = client.get("/health")

    assert res.status_code == 503
    assert res.json()["status"] == "degraded"
    assert res.json()["database_ready"] is False
