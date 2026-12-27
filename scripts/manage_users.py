"""Comptes Supabase : création des comptes de démonstration et attribution des rôles.

Usage (sur le poste de l'administrateur, jamais dans l'application) :
    python -m scripts.manage_users create-demo
    python -m scripts.manage_users set-role personne@exemple.com manager

Demande SUPABASE_URL et SUPABASE_SERVICE_ROLE_KEY dans .env. Cette clé donne tous les
droits sur le projet : elle ne doit être ni commitée ni passée aux conteneurs.
"""
import secrets
import sys

import httpx

from app.auth import ALL_ROLES
from app.config import get_settings

DEMO_ACCOUNTS = {
    "client@credisense.test": "client",
    "analyste@credisense.test": "analyst",
    "responsable@credisense.test": "manager",
}


def admin_client() -> httpx.Client:
    settings = get_settings()
    url, key = settings.supabase_url, settings.supabase_service_role_key
    if not url or not key:
        raise SystemExit("Définir SUPABASE_URL et SUPABASE_SERVICE_ROLE_KEY dans .env")
    return httpx.Client(
        base_url=f"{url.rstrip('/')}/auth/v1/admin",
        headers={"apikey": key, "Authorization": f"Bearer {key}"},
        timeout=15,
    )


def find_user(client: httpx.Client, email: str) -> dict | None:
    page = 1
    while True:
        response = client.get("/users", params={"page": page, "per_page": 100})
        response.raise_for_status()
        users = response.json()["users"]
        for user in users:
            if (user.get("email") or "").lower() == email.lower():
                return user
        if len(users) < 100:
            return None
        page += 1


def set_role(client: httpx.Client, email: str, role: str) -> None:
    user = find_user(client, email)
    if user is None:
        raise SystemExit(f"Compte introuvable : {email}")
    client.put(f"/users/{user['id']}", json={"app_metadata": {"role": role}}).raise_for_status()


def create_demo(client: httpx.Client) -> list[tuple[str, str, str | None]]:
    """(e-mail, rôle, mot de passe) ; mot de passe à None si le compte existait."""
    created = []
    for email, role in DEMO_ACCOUNTS.items():
        if find_user(client, email):
            set_role(client, email, role)
            created.append((email, role, None))
            continue
        password = secrets.token_urlsafe(12)
        client.post(
            "/users",
            json={"email": email, "password": password, "email_confirm": True,
                  "app_metadata": {"role": role}},
        ).raise_for_status()
        created.append((email, role, password))
    return created


def main(argv: list[str]) -> None:
    match argv:
        case ["create-demo"]:
            with admin_client() as client:
                for email, role, password in create_demo(client):
                    print(f"{role:8} {email}  {password or '(déjà existant, mot de passe inchangé)'}")
            print("Notez les mots de passe : ils ne seront plus affichés.")
        case ["set-role", email, role] if role in ALL_ROLES:
            with admin_client() as client:
                set_role(client, email, role)
            print(f"{email} : rôle {role}. Se reconnecter pour l'appliquer.")
        case _:
            raise SystemExit(f"{__doc__}\nRôles : {', '.join(sorted(ALL_ROLES))}")


if __name__ == "__main__":
    main(sys.argv[1:])
