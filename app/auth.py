"""Authentification (JWT Supabase, HS256) et rôles. Tout est refusé par défaut.

Le rôle est lu dans `app_metadata`, que seul le serveur d'authentification peut écrire.
`user_metadata` est modifiable par l'utilisateur : il est ignoré.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

ALLOWED_ROLES = frozenset({"analyst", "admin"})
MIN_SECRET_LENGTH = 32

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class User:
    sub: str
    role: str


def _unauthorized() -> HTTPException:
    # Message volontairement unique : ne pas dire pourquoi le token est refusé.
    return HTTPException(401, "Authentification requise", {"WWW-Authenticate": "Bearer"})


def require_analyst(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    settings = request.app.state.settings
    secret = settings.supabase_jwt_secret
    if not secret or len(secret) < MIN_SECRET_LENGTH:
        raise HTTPException(503, "Authentification non configurée")
    if credentials is None:
        raise _unauthorized()

    issuer = f"{settings.supabase_url.rstrip('/')}/auth/v1" if settings.supabase_url else None
    try:
        claims = jwt.decode(
            credentials.credentials,
            secret,
            algorithms=["HS256"],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "sub", "aud"]},
        )
    except jwt.InvalidTokenError:
        raise _unauthorized() from None

    metadata = claims.get("app_metadata")
    role = metadata.get("role") if isinstance(metadata, dict) else None
    if not isinstance(role, str) or role not in ALLOWED_ROLES:
        raise HTTPException(403, "Accès refusé")
    return User(sub=str(claims["sub"])[:128], role=role)


AnalystDep = Annotated[User, Depends(require_analyst)]
