"""Contrats du cycle de vie d'un dossier."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.agents.findings import Investigation
from app.schemas import CreditDecision, DecisionType, EmploymentStatus, LoanPurpose

Stage = Literal["verification", "decision", "committee", "approved", "rejected", "disbursed"]


class Contact(BaseModel):
    """Identifiants de contact. Seule leur empreinte est conservée."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    phone: str | None = Field(default=None, max_length=30, pattern=r"^\+?[0-9 .-]{6,30}$")
    email: str | None = Field(default=None, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    national_id: str | None = Field(default=None, max_length=30, pattern=r"^[A-Za-z0-9 -]{4,30}$")


class ClientRequest(BaseModel):
    """Demande déposée par le client : ni identifiant de dossier ni nom imposés d'ailleurs."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    applicant_name: str = Field(min_length=1, max_length=120)
    applicant_age: int = Field(ge=18, le=100)
    monthly_income: float = Field(ge=1, le=1e9)
    requested_amount: float = Field(gt=0, le=1e9)
    term_months: int = Field(ge=1, le=480)
    loan_purpose: LoanPurpose
    employment_status: EmploymentStatus
    months_employed: int = Field(default=0, ge=0, le=1200)
    existing_monthly_debt: float = Field(default=0, ge=0, le=1e9)
    open_credit_lines: int = Field(default=0, ge=0, le=100)
    prior_defaults: int = Field(default=0, ge=0, le=100)
    savings_balance: float = Field(default=0, ge=0, le=1e9)
    contact: Contact = Contact()


class TransitionRequest(BaseModel):
    to: Stage
    comment: str = Field(default="", max_length=1000)


class MessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    visible_to_client: bool = True


Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]


class QuestionsRequest(BaseModel):
    """Questions relues par l'analyste : elles sont montrées telles quelles au demandeur."""

    questions: list[Question] = Field(min_length=1, max_length=5)


class ClientMessage(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class Event(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    created_at: datetime
    role: str
    kind: str
    text: str
    visible_to_client: bool

    @field_validator("created_at")
    @classmethod
    def utc(cls, value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=UTC)  # SQLite perd le fuseau


class Notification(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    created_at: datetime
    subject: str
    status: str


class Link(BaseModel):
    """Autre dossier partageant une donnée."""

    application_id: str
    kinds: list[str]


class Copilot(BaseModel):
    summary: str
    next_action: str
    client_message: str


class DossierCard(BaseModel):
    application_id: str
    applicant_name: str
    requested_amount: float
    stage: Stage
    recommendation: DecisionType
    risk_score: float
    hours_in_stage: float
    overdue: bool
    links: int
    created_at: datetime


class Dossier(BaseModel):
    application_id: str
    applicant_name: str
    requested_amount: float
    term_months: int
    monthly_income: float
    stage: Stage
    decision: CreditDecision
    events: list[Event]
    links: list[Link]
    next_stages: list[Stage]
    comment_required: list[Stage]
    copilot: Copilot
    investigation: Investigation | None = None
    notifications: list[Notification]


class ClientDossier(BaseModel):
    """Vue du demandeur : aucune donnée de risque, de règle ni de fraude."""

    application_id: str
    requested_amount: float
    term_months: int
    stage: Stage
    documents: int
    created_at: datetime
    events: list[Event]
    awaiting_reply: bool


class Network(BaseModel):
    class Group(BaseModel):
        kind: str
        applications: list[str]

    groups: list[Group]


class StageStats(BaseModel):
    stage: Stage
    count: int
    overdue: int
    average_hours: float
    sla_hours: int | None


class Performance(BaseModel):
    stages: list[StageStats]
    closed: int
    agreement_rate: float | None = Field(
        description="Part des décisions humaines conformes à la recommandation"
    )
