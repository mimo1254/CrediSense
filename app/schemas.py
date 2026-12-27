"""Contrats de données du domaine crédit (Pydantic).

Tout le système (ML, règles, agents, API) échange ces objets : ils sont la source de
vérité des entrées/sorties. On les définit AVANT toute logique (contrats d'abord).
"""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Identifiant sûr pour une URL et un journal (pas d'espace ni de retour ligne).
APPLICATION_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"
MAX_AMOUNT = 1e9

# --- Énumérations métier ---------------------------------------------------------------
LoanPurpose = Literal["auto", "immobilier", "personnel", "professionnel", "etudes", "autre"]
EmploymentStatus = Literal[
    "cdi", "cdd", "independant", "fonctionnaire", "retraite", "sans_emploi", "autre"
]
DecisionType = Literal["approved", "manual_review", "rejected"]
ModelUsed = Literal["gradient_boosting", "logistic_regression", "ensemble", "none"]
Severity = Literal["info", "warn", "knockout"]


class LoanApplication(BaseModel):
    """Demande de prêt déposée par un client."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    application_id: str = Field(pattern=APPLICATION_ID_PATTERN)
    applicant_name: str = Field(min_length=1, max_length=120)
    applicant_age: int = Field(ge=18, le=100)

    monthly_income: float = Field(ge=1, le=MAX_AMOUNT, description="Revenu net mensuel déclaré (DT)")
    requested_amount: float = Field(gt=0, le=MAX_AMOUNT, description="Montant demandé (DT)")
    term_months: int = Field(ge=1, le=480, description="Durée de remboursement (mois)")

    loan_purpose: LoanPurpose
    employment_status: EmploymentStatus
    months_employed: int = Field(
        ge=0, le=1200, default=0, description="Ancienneté dans l'emploi (mois)"
    )

    existing_monthly_debt: float = Field(
        ge=0, le=MAX_AMOUNT, default=0.0, description="Mensualités de crédits en cours (DT)"
    )
    open_credit_lines: int = Field(ge=0, le=100, default=0, description="Nombre de crédits ouverts")
    prior_defaults: int = Field(ge=0, le=100, default=0, description="Incidents de paiement passés")
    savings_balance: float = Field(
        ge=0, le=MAX_AMOUNT, default=0.0, description="Épargne disponible (DT)"
    )

    application_date: date | None = None

    @property
    def estimated_installment(self) -> float:
        """Mensualité estimée du prêt (amortissement linéaire simplifié, hors intérêts)."""
        return self.requested_amount / self.term_months

    @property
    def debt_to_income(self) -> float:
        """Taux d'endettement estimé = (dette actuelle + mensualité du prêt) / revenu."""
        return (self.existing_monthly_debt + self.estimated_installment) / self.monthly_income


class RiskAssessment(BaseModel):
    """Sortie du modèle ML : probabilité de défaut + explicabilité (SHAP)."""

    model_config = {"protected_namespaces": ()}

    risk_score: float = Field(ge=0, le=1, description="Probabilité estimée de défaut (0..1)")
    is_high_risk: bool
    model_used: ModelUsed
    feature_contributions: dict[str, float] | None = Field(
        default=None,
        description="Contribution signée de chaque variable au score (SHAP) — explicabilité.",
    )


class RuleHit(BaseModel):
    """Une règle métier déclenchée, avec sa preuve concrète (explicabilité)."""

    id: str
    title: str
    weight: float = Field(ge=0)
    evidence: str
    severity: Severity = Field(default="warn", description="info | warn | knockout")


class CreditDecision(BaseModel):
    """Verdict final rendu sur une demande de prêt."""

    application_id: str
    decision: DecisionType
    confidence: float = Field(ge=0, le=1)
    report: str = Field(description="Rapport lisible (FR) expliquant la décision")
    risk_assessment: RiskAssessment
    reasons: list[str] = Field(default_factory=list, description="Raisons explicites")
    rule_hits: list[RuleHit] = Field(default_factory=list)
    degraded: bool = Field(
        default=False, description="True si repli déterministe utilisé (LLM indisponible)"
    )


class RulesResult(BaseModel):
    """Sortie du moteur de règles de politique de crédit."""

    rule_score: float = Field(ge=0, le=1, description="Score de risque issu des règles (0..1)")
    rule_hits: list[RuleHit] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    has_knockout: bool = Field(
        default=False, description="True si une règle éliminatoire (knockout) est déclenchée"
    )


class FusionResult(BaseModel):
    """Fusion probabiliste (OR) du score ML et du score de règles."""

    fused_score: float = Field(ge=0, le=1, description="Risque fusionné (0..1)")
    ml_score: float = Field(ge=0, le=1)
    rule_score: float = Field(ge=0, le=1)
    has_knockout: bool = False
    explanation: str = Field(description="Décomposition lisible de la fusion")


class PayslipFields(BaseModel):
    """Champs lus sur la fiche de paie (le nom du salarié n'est pas conservé)."""

    employer: str | None = None
    gross_salary: float | None = None
    net_salary: float | None = None


class DocumentReport(BaseModel):
    application_id: str
    fields: PayslipFields
    signals: list[RuleHit]
    decision: DecisionType = Field(description="Décision après prise en compte du document")


class DocumentCheck(BaseModel):
    """Contrôle déjà effectué sur un dossier."""

    declared_income: float
    fields: PayslipFields
    signals: list[RuleHit]
    created_at: datetime


class AnalyzeApplicationRequest(BaseModel):
    application: LoanApplication


class AnalyzeApplicationResponse(BaseModel):
    decision: CreditDecision
