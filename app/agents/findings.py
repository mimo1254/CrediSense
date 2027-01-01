"""Contrats de l'enquête."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Finding(BaseModel):
    tool: str
    title: str
    evidence: str
    attention: bool
    question: str = ""


class Step(BaseModel):
    tool: str
    reason: str
    chosen_by: Literal["llm", "rules"]


class Investigation(BaseModel):
    created_at: str
    mode: Literal["llm", "rules"]
    ambiguous: bool
    steps: list[Step]
    findings: list[Finding]
    summary: str
    questions: list[str] = Field(max_length=5)
