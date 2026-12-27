"""Authentification (JWT Supabase), rôles et limite de débit. Tout est refusé par défaut.

Deux modes de signature, jamais mélangés : HS256 avec le secret partagé, ou ES256/RS256
avec les clés publiques du projet Supabase (JWKS). Le rôle est lu dans `app_metadata`, que
seul le serveur d'authentification peut écrire ; `user_metadata` est ignoré.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings

STAFF_ROLES = frozenset({"analyst", "manager", "admin"})
CLIENT_ROLES = frozenset({"client"})
MANAGER_ROLES = frozenset({"manager", "admin"})
ALL_ROLES = STAFF_ROLES | CLIENT_ROLES
ASYMMETRIC_ALGORITHMS = ("ES256", "RS256")
MIN_SECRET_LENGTH = 32

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class User:
    sub: str
    role: str
    email: str | None = None


def _unauthorized() -> HTTPException:
    # Message volontairement unique : ne pas dire pourquoi le token est refusé.
    return HTTPException(401, "Authentification requise", {"WWW-Authenticate": "Bearer"})


def auth_configured(settings: Settings) -> bool:
    secret = settings.supabase_jwt_secret
    return bool(settings.supabase_url) or bool(secret and len(secret) >= MIN_SECRET_LENGTH)


@lru_cache
def _jwks_client(supabase_url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{supabase_url}/auth/v1/.well-known/jwks.json", timeout=5)


def _decode(token: str, settings: Settings) -> dict:
    url = settings.supabase_url.rstrip("/") if settings.supabase_url else None
    algorithm = jwt.get_unverified_header(token).get("alg")
    secret = settings.supabase_jwt_secret
    if algorithm == "HS256" and secret and len(secret) >= MIN_SECRET_LENGTH:
        key, algorithms = secret, ["HS256"]
    elif algorithm in ASYMMETRIC_ALGORITHMS and url:
        key = _jwks_client(url).get_signing_key_from_jwt(token).key
        algorithms = list(ASYMMETRIC_ALGORITHMS)
    else:
        raise jwt.InvalidAlgorithmError("algorithme refusé")
    return jwt.decode(
        token,
        key,
        algorithms=algorithms,
        audience="authenticated",
        issuer=f"{url}/auth/v1" if url else None,
        options={"require": ["exp", "sub", "aud"]},
    )


def require_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    settings = request.app.state.settings
    if not auth_configured(settings):
        raise HTTPException(503, "Authentification non configurée")
    if credentials is None:
        raise _unauthorized()
    try:
        claims = _decode(credentials.credentials, settings)
    except jwt.PyJWTError:
        raise _unauthorized() from None

    metadata = claims.get("app_metadata")
    role = metadata.get("role") if isinstance(metadata, dict) else None
    if not isinstance(role, str) or role not in ALL_ROLES:
        raise HTTPException(403, "Accès refusé")
    email = claims.get("email")
    return User(
        sub=str(claims["sub"])[:128], role=role,
        email=email[:254] if isinstance(email, str) else None,
    )


UserDep = Annotated[User, Depends(require_user)]


def require_analyst(user: UserDep) -> User:
    """Personnel : analyste, responsable ou administrateur."""
    if user.role not in STAFF_ROLES:
        raise HTTPException(403, "Accès refusé")
    return user


def require_client(user: UserDep) -> User:
    if user.role not in CLIENT_ROLES:
        raise HTTPException(403, "Accès refusé")
    return user


def require_manager(user: UserDep) -> User:
    if user.role not in MANAGER_ROLES:
        raise HTTPException(403, "Réservé aux responsables")
    return user


AnalystDep = Annotated[User, Depends(require_analyst)]
ManagerDep = Annotated[User, Depends(require_manager)]
ClientDep = Annotated[User, Depends(require_client)]


def limit_writes(request: Request, user: UserDep) -> None:
    """Fenêtre glissante d'une minute par utilisateur.

    shortcut: compteur en mémoire, valable pour un seul processus ; passer à Redis
    si l'API tourne en plusieurs instances.
    """
    limit = request.app.state.settings.rate_limit_per_minute
    hits: dict[str, list[float]] = request.app.state.write_hits
    now = time.monotonic()
    recent = [t for t in hits.get(user.sub, []) if now - t < 60]
    if len(recent) >= limit:
        hits[user.sub] = recent
        raise HTTPException(429, "Trop de requêtes", {"Retry-After": "60"})
    hits[user.sub] = [*recent, now]
