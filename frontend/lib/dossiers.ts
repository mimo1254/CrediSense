// Types et libellés du cycle de vie (sans code serveur : utilisables partout).
import type { CreditDecision, Decision } from "./api";

export type Stage = "verification" | "decision" | "committee" | "approved" | "rejected" | "disbursed";

export const STAGE_LABELS: Record<Stage, string> = {
  verification: "Vérification des pièces",
  decision: "Décision",
  committee: "Comité de crédit",
  approved: "Approuvé",
  rejected: "Refusé",
  disbursed: "Débloqué",
};
export const STAGES = Object.keys(STAGE_LABELS) as Stage[];

export const STAGE_BADGE: Record<Stage, string> = {
  verification: "neutral",
  decision: "neutral",
  committee: "manual_review",
  approved: "approved",
  rejected: "rejected",
  disbursed: "approved",
};

export const ACTION_LABELS: Record<Stage, string> = {
  verification: "Redemander des pièces",
  decision: "Passer à la décision",
  committee: "Envoyer au comité",
  approved: "Approuver",
  rejected: "Refuser",
  disbursed: "Débloquer les fonds",
};

export type DossierEvent = { created_at: string; role: string; kind: string; text: string; visible_to_client: boolean };
export type Card = {
  application_id: string; applicant_name: string; requested_amount: number; stage: Stage;
  recommendation: Decision; risk_score: number; hours_in_stage: number; overdue: boolean; links: number;
};
export type Investigation = {
  created_at: string; mode: "llm" | "rules"; ambiguous: boolean;
  steps: { tool: string; reason: string; chosen_by: "llm" | "rules" }[];
  findings: { tool: string; title: string; evidence: string; attention: boolean; question: string }[];
  summary: string; questions: string[];
};
export type Dossier = {
  investigation: Investigation | null;
  application_id: string; applicant_name: string; requested_amount: number; term_months: number;
  monthly_income: number; stage: Stage; decision: CreditDecision; events: DossierEvent[];
  links: { application_id: string; kinds: string[] }[]; next_stages: Stage[]; comment_required: Stage[];
  copilot: { summary: string; next_action: string; client_message: string };
  notifications: { created_at: string; subject: string; status: string }[];
};
export type ClientDossier = {
  application_id: string; requested_amount: number; term_months: number; stage: Stage;
  documents: number; created_at: string; events: DossierEvent[]; awaiting_reply: boolean;
};
export type Network = { groups: { kind: string; applications: string[] }[] };
export type Performance = {
  stages: { stage: Stage; count: number; overdue: number; average_hours: number; sla_hours: number | null }[];
  closed: number; agreement_rate: number | null;
};

export const amount = (n: number) => `${n.toLocaleString("fr-FR")} DT`;
export const when = (iso: string) =>
  new Date(iso).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short", timeZone: "Africa/Tunis" });
