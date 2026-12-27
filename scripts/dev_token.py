"""Affiche un token analyste d'une heure, pour la démo locale seulement.

Usage : python -m scripts.dev_token
"""
import time

import jwt

from app.auth import MIN_SECRET_LENGTH
from app.config import get_settings


def main() -> None:
    settings = get_settings()
    secret = settings.supabase_jwt_secret
    if settings.app_env == "production":
        raise SystemExit("Refusé : APP_ENV=production.")
    if not secret or len(secret) < MIN_SECRET_LENGTH:
        raise SystemExit(f"Définir SUPABASE_JWT_SECRET ({MIN_SECRET_LENGTH} caractères min.) dans .env")
    claims = {
        "sub": "demo-analyst",
        "aud": "authenticated",
        "exp": int(time.time()) + 3600,
        "app_metadata": {"role": "analyst"},
    }
    if settings.supabase_url:
        claims["iss"] = f"{settings.supabase_url.rstrip('/')}/auth/v1"
    print(jwt.encode(claims, secret, algorithm="HS256"))


if __name__ == "__main__":
    main()
