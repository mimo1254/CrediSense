import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)

    app = FastAPI(title="CrediSense API")

    origins = [o.strip() for o in settings.cors_allowed_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict:
        """Sonde de disponibilité. Reste publique et répond toujours, même sans
        clé API ni auth configurées (principe de dégradation gracieuse)."""
        return {
            "status": "ok",
            "env": settings.app_env,
            "llm_configured": bool(settings.openai_api_key),
            "auth_configured": bool(settings.supabase_jwt_secret),
        }

    return app


app = create_app()
