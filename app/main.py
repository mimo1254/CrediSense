import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.api.applications import router as applications_router
from app.api.applications import stats_router
from app.api.rules import router as rules_router
from app.api.client import router as client_router
from app.api.documents import router as documents_router
from app.api.dossiers import me_router
from app.api.dossiers import router as dossiers_router
from app.api.model import router as model_router
from app.api.offers import router as offers_router
from app.auth import auth_configured
from app.config import Settings, get_settings
from app.db.models import DecisionRecord, DocumentRecord, EventRecord, IdentifierRecord
from app.db.session import build_engine
from app.ml.model import RiskModel

logger = logging.getLogger(__name__)

MAX_BODY_BYTES = 64 * 1024


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = build_engine(settings.database_url)
        app.state.model = RiskModel.load()  # une seule fois, au démarrage
        yield
        app.state.engine.dispose()

    # La documentation interactive est désactivée en production.
    production = settings.app_env == "production"
    app = FastAPI(
        title="CrediSense API",
        lifespan=lifespan,
        max_body_size=MAX_BODY_BYTES,
        docs_url=None if production else "/docs",
        redoc_url=None,
        openapi_url=None if production else "/openapi.json",
    )
    app.state.settings = settings
    app.state.write_hits = {}

    origins = [o.strip() for o in settings.cors_allowed_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"  # données financières
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Ne pas renvoyer les valeurs reçues (données personnelles, NaN non sérialisable).
        errors = [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.get("/health")
    def health(response: Response) -> dict:
        """Sonde de disponibilité, publique. LLM et auth sont optionnels, la base non :
        sans la table des décisions (migration non lancée), réponse 503."""
        try:
            with app.state.engine.connect() as connection:
                for model in (DecisionRecord, DocumentRecord, EventRecord, IdentifierRecord):
                    connection.execute(select(model.__table__).limit(0))
            database_ready = True
        except SQLAlchemyError:
            logger.warning("Base indisponible ou migration non appliquée")
            database_ready = False
            response.status_code = 503
        return {
            "status": "ok" if database_ready else "degraded",
            "env": settings.app_env,
            "database_ready": database_ready,
            "llm_configured": bool(settings.ollama_model),
            "auth_configured": auth_configured(settings),
        }

    app.include_router(applications_router)
    app.include_router(documents_router)
    app.include_router(stats_router)
    app.include_router(rules_router)
    app.include_router(me_router)
    app.include_router(dossiers_router)
    app.include_router(client_router)
    app.include_router(offers_router)
    app.include_router(model_router)
    return app


app = create_app()
