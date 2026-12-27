"use client";

import { useEffect, useRef, useState, useTransition } from "react";
import { analyze, previewRules } from "../actions";

type Field = [name: string, label: string, min: number, value: number | undefined, required: boolean];

const LOAN: Field[] = [
  ["requested_amount", "Montant demandé (DT)", 1, undefined, true],
  ["term_months", "Durée (mois)", 1, 36, true],
];
const FINANCES: Field[] = [
  ["monthly_income", "Revenu net mensuel (DT)", 1, undefined, true],
  ["months_employed", "Ancienneté (mois)", 0, 0, false],
  ["existing_monthly_debt", "Mensualités en cours (DT)", 0, 0, false],
  ["open_credit_lines", "Crédits ouverts", 0, 0, false],
  ["prior_defaults", "Incidents de paiement", 0, 0, false],
  ["savings_balance", "Épargne (DT)", 0, 0, false],
];
const PURPOSES: [string, string][] = [
  ["auto", "Voiture"], ["immobilier", "Immobilier"], ["personnel", "Personnel"],
  ["professionnel", "Professionnel"], ["etudes", "Études"], ["autre", "Autre"],
];
const JOBS: [string, string][] = [
  ["cdi", "CDI"], ["cdd", "CDD"], ["independant", "Indépendant"], ["fonctionnaire", "Fonctionnaire"],
  ["retraite", "Retraité"], ["sans_emploi", "Sans emploi"], ["autre", "Autre"],
];

// Profils fictifs pour essayer l'outil sans tout saisir.
const PRESETS: [string, Record<string, string | number>][] = [
  ["Dossier solide", { applicant_age: 38, requested_amount: 8000, term_months: 36, monthly_income: 4500, months_employed: 84,
    existing_monthly_debt: 300, open_credit_lines: 1, prior_defaults: 0, savings_balance: 12000, employment_status: "cdi" }],
  ["Cas limite", { applicant_age: 29, requested_amount: 18000, term_months: 48, monthly_income: 1900, months_employed: 14,
    existing_monthly_debt: 550, open_credit_lines: 2, prior_defaults: 1, savings_balance: 900, employment_status: "cdd" }],
  ["Profil à risque", { applicant_age: 24, requested_amount: 30000, term_months: 60, monthly_income: 900, months_employed: 0,
    existing_monthly_debt: 500, open_credit_lines: 5, prior_defaults: 3, savings_balance: 0, employment_status: "sans_emploi" }],
];

const SEVERITY = { info: "approved", warn: "manual_review", knockout: "rejected" } as const;

const numbers = (fields: Field[]) =>
  fields.map(([name, label, min, value, required]) => (
    <label key={name}>
      {label}
      <input name={name} type="number" min={min} step="any" defaultValue={value} required={required} />
    </label>
  ));

const select = (name: string, label: string, options: [string, string][]) => (
  <label>
    {label}
    <select name={name}>{options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select>
  </label>
);

export function ApplicationForm() {
  const form = useRef<HTMLFormElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const latest = useRef(0);
  const [hits, setHits] = useState<Awaited<ReturnType<typeof previewRules>>>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  // Un aperçu en attente ne doit pas s'exécuter après avoir quitté la page.
  useEffect(() => () => clearTimeout(timer.current), []);

  function refresh() {
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      if (!form.current) return;
      const ticket = ++latest.current;
      const result = await previewRules(new FormData(form.current)).catch(() => null);
      if (ticket === latest.current) setHits(result); // ignore une réponse dépassée
    }, 400);
  }

  function fill(values: Record<string, string | number>) {
    const all = { application_id: `DEMO-${Date.now().toString(36).toUpperCase()}`, applicant_name: "Profil fictif", loan_purpose: "personnel", ...values };
    for (const [name, value] of Object.entries(all)) {
      (form.current!.elements.namedItem(name) as HTMLInputElement).value = String(value);
    }
    setError(null);
    refresh();
  }

  // onSubmit plutôt que action= : la saisie reste en place si l'API refuse.
  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    clearTimeout(timer.current);
    const data = new FormData(event.currentTarget);
    setError(null);
    startTransition(async () => {
      const message = await analyze(data);
      if (message) setError(message);
    });
  }

  return (
    <div className="workspace">
      <form ref={form} onSubmit={submit} onInput={refresh} className="stack">
        <div className="pills" role="group" aria-label="Préremplir avec un profil fictif">
          {PRESETS.map(([label, values]) => (
            <button type="button" key={label} onClick={() => fill(values)}>{label}</button>
          ))}
        </div>
        <fieldset className="card">
          <legend>Demandeur</legend>
          <div className="fields">
            <label>Identifiant du dossier<input name="application_id" required pattern="[A-Za-z0-9_\-]{1,64}" /></label>
            <label>Nom<input name="applicant_name" required maxLength={120} /></label>
            <label>Âge<input name="applicant_age" type="number" min={18} required /></label>
          </div>
        </fieldset>
        <fieldset className="card">
          <legend>Prêt</legend>
          <div className="fields">{numbers(LOAN)}{select("loan_purpose", "Objet", PURPOSES)}</div>
        </fieldset>
        <fieldset className="card">
          <legend>Situation financière</legend>
          <div className="fields">{select("employment_status", "Emploi", JOBS)}{numbers(FINANCES)}</div>
        </fieldset>
        {error && <p className="notice" role="alert">{error}</p>}
        <button className="btn" disabled={pending}>{pending ? "Analyse en cours…" : "Analyser la demande"}</button>
      </form>

      <aside className="card" aria-live="polite">
        <h2>Signaux en direct</h2>
        {hits === null ? (
          <p className="muted gap">Remplissez les champs obligatoires, ou choisissez un profil fictif.</p>
        ) : hits.length === 0 ? (
          <p className="notice info">Aucune règle de politique déclenchée.</p>
        ) : (
          <ul className="evidence">
            {hits.map((hit) => (
              <li key={hit.id}>
                <span className={`badge ${SEVERITY[hit.severity as keyof typeof SEVERITY]}`}>{hit.title}</span>
                <p className="muted">{hit.evidence}</p>
              </li>
            ))}
          </ul>
        )}
        <p className="muted gap small">Aperçu des règles seules. La décision ajoute le score de risque du modèle.</p>
      </aside>
    </div>
  );
}
