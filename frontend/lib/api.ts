// Appels à l'API, côté serveur uniquement : le token ne quitte jamais le cookie httpOnly.
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { COOKIE } from "./session";

export const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";
export { COOKIE } from "./session";

export type Decision = "approved" | "manual_review" | "rejected";

export const LABELS: Record<Decision, string> = {
  approved: "Approuvée",
  manual_review: "Examen manuel",
  rejected: "Refusée",
};

export type RuleHit = { id: string; title: string; evidence: string; severity: string };

export type CreditDecision = {
  application_id: string;
  decision: Decision;
  report: string;
  reasons: string[];
  rule_hits: RuleHit[];
  degraded: boolean;
  confidence: number;
  risk_assessment: { risk_score: number; model_used: string };
};

export type Summary = {
  application_id: string;
  decision: Decision;
  degraded: boolean;
  risk_score: number;
  created_at: string;
};

export type Stats = {
  total: number;
  by_decision: Record<Decision, number>;
  average_risk: number;
  risk_histogram: number[];
};

export type RuleInfo = {
  id: string;
  title: string;
  severity: "info" | "warn" | "knockout";
  weight: number;
  condition: string;
  enabled: boolean;
};

export type Backtest = {
  total: number;
  before: Record<Decision, number>;
  after: Record<Decision, number>;
  changed: { application_id: string; before: Decision; after: Decision }[];
};

export type DocumentCheck = {
  declared_income: number;
  fields: { employer: string | null; gross_salary: number | null; net_salary: number | null };
  signals: RuleHit[];
  created_at: string;
};

export async function currentRole(): Promise<string | null> {
  const token = (await cookies()).get(COOKIE)?.value;
  if (!token) return null;
  try {
    const response = await fetch(`${API_URL}/me`, {
      cache: "no-store", signal: AbortSignal.timeout(3000), headers: { Authorization: `Bearer ${token}` },
    });
    return response.ok ? (await response.json()).role : null;
  } catch {
    return null;
  }
}

export async function apiHealthy(): Promise<boolean> {
  try {
    return (await fetch(`${API_URL}/health`, { cache: "no-store", signal: AbortSignal.timeout(2000) })).ok;
  } catch {
    return false;
  }
}

const ERRORS: Record<string, string> = {
  "401": "Session expirée ou identifiants refusés.",
  "403": "Votre rôle ne donne pas accès à cette application.",
  "404": "Demande introuvable.",
  "409": "Déjà traité : cette demande ou ce document existe.",
  "413": "Fichier trop volumineux (2 Mo maximum).",
  "422": "Saisie ou fichier refusé.",
  "429": "Trop de requêtes. Réessayez dans une minute.",
  "503": "Service non configuré ou base indisponible.",
  down: "L'API ne répond pas.",
  comment: "Justifiez ce choix en 10 caractères au moins.",
  questions: "Envoyez 1 à 5 questions, de 5 à 300 caractères chacune.",
};

// Seuls des codes passent par l'URL : aucun texte libre n'est affiché depuis la requête.
export function errorMessage(code?: string): string | null {
  return code ? (ERRORS[code] ?? "Erreur inattendue.") : null;
}

export async function api(path: string, init: RequestInit = {}): Promise<Response> {
  const token = (await cookies()).get(COOKIE)?.value;
  if (!token) redirect("/login");
  try {
    return await fetch(`${API_URL}${path}`, {
      ...init,
      cache: "no-store",
      headers: { ...init.headers, Authorization: `Bearer ${token}` },
    });
  } catch {
    return new Response(null, { status: 502 });
  }
}

export function errorCode(response: Response): string {
  return response.status === 502 ? "down" : String(response.status);
}
