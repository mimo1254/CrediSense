"""Appel à un modèle de langage local (Ollama) avec sortie structurée."""
from __future__ import annotations

from typing import TypeVar

import httpx
from pydantic import BaseModel

from app.config import Settings

T = TypeVar("T", bound=BaseModel)
LLM_ERRORS = (httpx.HTTPError, ValueError, KeyError, TypeError)


def ask(system: str, user: str, schema: type[T], settings: Settings) -> T:
    response = httpx.post(
        f"{settings.ollama_base_url.rstrip('/')}/api/chat",
        json={
            "model": settings.ollama_model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "format": schema.model_json_schema(),
            "think": False,
            "stream": False,
            "options": {"temperature": 0},
        },
        timeout=settings.ollama_timeout_seconds,
    )
    response.raise_for_status()
    return schema.model_validate_json(response.json()["message"]["content"])
