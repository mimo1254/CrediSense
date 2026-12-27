import { analyze } from "../actions";
import { SubmitButton } from "../submit-button";
import { errorMessage } from "@/lib/api";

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

export default async function New({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const message = errorMessage((await searchParams).error);
  return (
    <div className="narrow stack">
      <h1>Nouvelle demande</h1>
      <p className="muted">Utilisez des données fictives uniquement.</p>
      {message && <p className="notice" role="alert">{message}</p>}
      <form action={analyze} className="stack">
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
        <SubmitButton label="Analyser la demande" pending="Analyse en cours…" />
      </form>
    </div>
  );
}
