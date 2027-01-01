"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { api, errorCode, errorMessage, type Backtest, type RuleHit } from "@/lib/api";
import { COOKIE, passwordSession, REFRESH_COOKIE, revoke, sessionCookies, type Session } from "@/lib/session";
import { STAGES } from "@/lib/dossiers";

const ID = /^[A-Za-z0-9_-]{1,64}$/;
const NUMBERS = [
  "applicant_age",
  "monthly_income",
  "requested_amount",
  "term_months",
  "months_employed",
  "existing_monthly_debt",
  "open_credit_lines",
  "prior_defaults",
  "savings_balance",
];
const TEXTS = ["application_id", "applicant_name", "loan_purpose", "employment_status"];

/** Supabase si configuré ; sinon un token de développement collé à la main. */
async function openSession(form: FormData): Promise<Session | null> {
  if (process.env.SUPABASE_URL && process.env.SUPABASE_ANON_KEY) {
    return passwordSession(form.get("email"), form.get("password"));
  }
  const token = String(form.get("token") ?? "").trim();
  return token ? { access_token: token } : null;
}

export async function login(form: FormData) {
  const session = await openSession(form);
  if (!session) redirect("/login?error=401");
  const store = await cookies();
  store.delete(REFRESH_COOKIE);
  for (const cookie of sessionCookies(session)) store.set(cookie);
  const check = await api("/me");
  if (!check.ok) {
    store.delete(COOKIE);
    store.delete(REFRESH_COOKIE);
    redirect(`/login?error=${errorCode(check)}`);
  }
  redirect((await check.json()).role === "client" ? "/espace" : "/dashboard");
}

export async function logout() {
  const store = await cookies();
  const token = store.get(COOKIE)?.value;
  if (token) await revoke(token);
  store.delete(COOKIE);
  store.delete(REFRESH_COOKIE);
  redirect("/");
}

function readApplication(form: FormData) {
  const application: Record<string, string | number> = {};
  for (const name of TEXTS) application[name] = String(form.get(name) ?? "").trim();
  for (const name of NUMBERS) {
    const raw = String(form.get(name) ?? "").trim();
    if (raw !== "") application[name] = Number(raw);
  }
  return application;
}

const postApplication = (path: string, application: Record<string, string | number>) =>
  api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ application }),
  });

/** Règles que déclencherait le formulaire en cours ; null tant qu'il est incomplet. */
export async function previewRules(form: FormData): Promise<RuleHit[] | null> {
  const application = { ...readApplication(form), application_id: "APERCU", applicant_name: "Apercu" };
  const response = await postApplication("/rules/preview", application);
  return response.ok ? response.json() : null;
}

/** Renvoie un message d'erreur, ou redirige vers le dossier créé. */
export async function analyze(form: FormData): Promise<string | null> {
  const application = readApplication(form);
  // L'API valide tout : ici on ne fait que transmettre.
  const response = await postApplication("/applications/analyze", application);
  if (!response.ok) return errorMessage(errorCode(response));
  redirect(`/applications/${encodeURIComponent(String(application.application_id))}`);
}

export async function uploadPayslip(applicationId: string, form: FormData) {
  // L'argument d'une action vient du client : on le revalide avant de construire l'URL.
  if (!ID.test(applicationId)) redirect("/applications");
  const file = form.get("file");
  const body = new FormData();
  if (file instanceof File) body.set("file", file);
  const response = await api(`/applications/${applicationId}/documents`, { method: "POST", body });
  const query = response.ok
    ? `signals=${(await response.json()).signals.length}`
    : `error=${errorCode(response)}`;
  redirect(`/applications/${applicationId}?tab=documents&${query}`);
}

const json = (path: string, body: unknown) =>
  api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export async function transition(applicationId: string, form: FormData) {
  if (!ID.test(applicationId)) redirect("/applications");
  const to = STAGES.find((s) => s === form.get("to"));
  const response = await json(`/dossiers/${applicationId}/transition`, {
    to, comment: String(form.get("comment") ?? ""),
  });
  const code = response.status === 422 ? "comment" : errorCode(response);
  redirect(`/applications/${applicationId}${response.ok ? "" : `?error=${code}`}`);
}

export async function staffMessage(applicationId: string, form: FormData) {
  if (!ID.test(applicationId)) redirect("/applications");
  const response = await json(`/dossiers/${applicationId}/messages`, {
    text: String(form.get("text") ?? ""), visible_to_client: form.get("visible") === "on",
  });
  redirect(`/applications/${applicationId}?tab=journal${response.ok ? "" : `&error=${errorCode(response)}`}`);
}

export async function submitRequest(form: FormData) {
  const application: Record<string, unknown> = readApplication(form);
  delete application.application_id;
  application.contact = Object.fromEntries(
    ["phone", "email", "national_id"].map((n) => [n, String(form.get(n) ?? "").trim() || null]),
  );
  const response = await json("/client/applications", application);
  if (!response.ok) redirect(`/espace/nouvelle?error=${errorCode(response)}`);
  redirect(`/espace/${(await response.json()).application_id}`);
}

export async function clientUpload(applicationId: string, form: FormData) {
  if (!ID.test(applicationId)) redirect("/espace");
  const file = form.get("file");
  const body = new FormData();
  if (file instanceof File) body.set("file", file);
  const response = await api(`/client/applications/${applicationId}/documents`, { method: "POST", body });
  redirect(`/espace/${applicationId}?${response.ok ? "sent=1" : `error=${errorCode(response)}`}`);
}

export async function clientMessage(applicationId: string, form: FormData) {
  if (!ID.test(applicationId)) redirect("/espace");
  const response = await json(`/client/applications/${applicationId}/messages`, {
    text: String(form.get("text") ?? ""),
  });
  redirect(`/espace/${applicationId}?${response.ok ? "sent=1" : `error=${errorCode(response)}`}`);
}

export async function sendQuestions(applicationId: string, form: FormData) {
  if (!ID.test(applicationId)) redirect("/applications");
  const questions = String(form.get("questions") ?? "").split("\n").map((q) => q.trim()).filter(Boolean);
  const response = await json(`/dossiers/${applicationId}/questions`, { questions });
  const code = response.status === 422 ? "questions" : errorCode(response);
  redirect(`/applications/${applicationId}?tab=enquete&${response.ok ? "sent=1" : `error=${code}`}`);
}

export type PolicyState = { error?: string | null; saved?: boolean; backtest?: Backtest };

/** Essaie ou enregistre les réglages. Le rôle est contrôlé par l'API. */
export async function policy(_: PolicyState, form: FormData): Promise<PolicyState> {
  const changes: Record<string, { enabled: boolean; weight: number }> = {};
  for (const [name, value] of form.entries()) {
    if (!name.startsWith("w:")) continue;
    const id = name.slice(2);
    changes[id] = { enabled: form.get(`on:${id}`) === "on", weight: Number(value) };
  }
  const save = form.get("intent") === "save";
  const response = await api(save ? "/rules" : "/rules/backtest", {
    method: save ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ changes }),
  });
  if (!response.ok) return { error: errorMessage(errorCode(response)) };
  return save ? { saved: true } : { backtest: await response.json() };
}

export async function investigate(applicationId: string) {
  if (!ID.test(applicationId)) redirect("/applications");
  const response = await api(`/dossiers/${applicationId}/investigation`, { method: "POST" });
  redirect(`/applications/${applicationId}?tab=enquete${response.ok ? "" : `&error=${errorCode(response)}`}`);
}
