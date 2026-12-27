"""Affiche un token d'une heure, pour la démo locale seulement.

Usage : python -m scripts.dev_token [client|analyst|manager]
"""
import sys
import time

import jwt

from app.auth import ALL_ROLES, MIN_SECRET_LENGTH
from app.config import get_settings


def main() -> None:
    settings = get_settings()
    secret = settings.supabase_jwt_secret
    role = sys.argv[1] if len(sys.argv) > 1 else "analyst"
    if settings.app_env == "production":
        raise SystemExit("Refusé : APP_ENV=production.")
    if role not in ALL_ROLES:
        raise SystemExit(f"Rôle inconnu. Choix : {', '.join(sorted(ALL_ROLES))}")
    if not secret or len(secret) < MIN_SECRET_LENGTH:
        raise SystemExit(f"Définir SUPABASE_JWT_SECRET ({MIN_SECRET_LENGTH} caractères min.) dans .env")
    claims = {
        "sub": f"demo-{role}",
        "aud": "authenticated",
        "exp": int(time.time()) + 3600,
        "app_metadata": {"role": role},
    }
    if settings.supabase_url:
        claims["iss"] = f"{settings.supabase_url.rstrip('/')}/auth/v1"
    print(jwt.encode(claims, secret, algorithm="HS256"))


if __name__ == "__main__":
    main()
