import { analyze } from "../actions";
import { errorMessage } from "@/lib/api";

const NUMBERS: [string, string, number, number | undefined, boolean][] = [
  // nom, libellé, minimum, défaut, obligatoire
  ["applicant_age", "Âge", 18, undefined, true],
  ["monthly_income", "Revenu net mensuel (DT)", 1, undefined, true],
  ["requested_amount", "Montant demandé (DT)", 1, undefined, true],
  ["term_months", "Durée (mois)", 1, 36, true],
  ["months_employed", "Ancienneté (mois)", 0, 0, false],
  ["existing_monthly_debt", "Mensualités en cours (DT)", 0, 0, false],
  ["open_credit_lines", "Crédits ouverts", 0, 0, false],
  ["prior_defaults", "Incidents de paiement", 0, 0, false],
  ["savings_balance", "Épargne (DT)", 0, 0, false],
];
const PURPOSES = ["auto", "immobilier", "personnel", "professionnel", "etudes", "autre"];
const JOBS = ["cdi", "cdd", "independant", "fonctionnaire", "retraite", "sans_emploi", "autre"];

export default async function New({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const message = errorMessage((await searchParams).error);
  return (
    <>
      <h1>Nouvelle demande</h1>
      {message && <p className="notice" role="alert">{message}</p>}
      <p className="muted">Données fictives uniquement.</p>
      <form action={analyze} className="grid">
        <label>Identifiant<input name="application_id" required pattern="[A-Za-z0-9_\-]{1,64}" /></label>
        <label>Nom du demandeur<input name="applicant_name" required maxLength={120} /></label>
        {NUMBERS.map(([name, label, min, value, required]) => (
          <label key={name}>
            {label}
            <input name={name} type="number" min={min} step="any" defaultValue={value} required={required} />
          </label>
        ))}
        <label>Objet du prêt<select name="loan_purpose">{PURPOSES.map((v) => <option key={v}>{v}</option>)}</select></label>
        <label>Situation<select name="employment_status">{JOBS.map((v) => <option key={v}>{v}</option>)}</select></label>
        <button className="full">Analyser</button>
      </form>
    </>
  );
}
