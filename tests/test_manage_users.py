"""Script des comptes, contre une fausse API Supabase."""
import json

import httpx

from app.db.session import normalize_url
from scripts.manage_users import create_demo


def test_create_demo_sets_roles_and_keeps_existing_accounts():
    users = [{"id": "u1", "email": "client@credisense.test"}]
    writes = []

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json={"users": users})
        writes.append((request.method, request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={})

    client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://x/admin")
    result = create_demo(client)

    assert result[0] == ("client@credisense.test", "client", None)
    assert writes[0] == ("PUT", "/admin/users/u1", {"app_metadata": {"role": "client"}})
    posted = [body for method, _, body in writes if method == "POST"]
    assert [b["app_metadata"]["role"] for b in posted] == ["analyst", "manager"]
    assert len({b["password"] for b in posted}) == 2


def test_supabase_connection_string_gets_the_installed_driver():
    assert normalize_url("postgresql://u:p@h:5432/db") == "postgresql+psycopg://u:p@h:5432/db"
    assert normalize_url("sqlite:///x.db") == "sqlite:///x.db"
