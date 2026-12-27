import Link from "next/link";
import { submitRequest } from "../../actions";
import { SubmitButton } from "../../submit-button";
import { errorMessage } from "@/lib/api";

export default async function NewRequest({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const message = errorMessage((await searchParams).error);
  const number = (name: string, label: string, min: number, value?: number) => (
    <label>{label}<input type="number" name={name} min={min} step="any" defaultValue={value} required /></label>
  );
  return (
    <div className="narrow stack">
      <p><Link href="/espace">Retour à mes demandes</Link></p>
      <h1>Nouvelle demande de prêt</h1>
      {message && <p className="notice" role="alert">{message}</p>}
      <form action={submitRequest} className="stack">
        <fieldset className="card">
          <legend>Votre prêt</legend>
          <div className="fields">
          {number("requested_amount", "Montant (DT)", 1)}
          {number("term_months", "Durée (mois)", 1, 36)}
          <label>Objet
            <select name="loan_purpose" defaultValue="personnel">
              <option value="auto">Automobile</option><option value="immobilier">Immobilier</option>
              <option value="personnel">Personnel</option><option value="professionnel">Professionnel</option>
              <option value="etudes">Études</option><option value="autre">Autre</option>
            </select>
          </label>
          </div>
        </fieldset>
        <fieldset className="card">
          <legend>Votre situation</legend>
          <div className="fields">
          <label>Nom complet<input name="applicant_name" maxLength={120} required autoComplete="name" /></label>
          {number("applicant_age", "Âge", 18)}
          {number("monthly_income", "Revenu net mensuel (DT)", 1)}
          <label>Emploi
            <select name="employment_status" defaultValue="cdi">
              <option value="cdi">CDI</option><option value="cdd">CDD</option>
              <option value="independant">Indépendant</option><option value="fonctionnaire">Fonctionnaire</option>
              <option value="retraite">Retraité</option><option value="sans_emploi">Sans emploi</option>
              <option value="autre">Autre</option>
            </select>
          </label>
          {number("months_employed", "Ancienneté (mois)", 0, 0)}
          {number("existing_monthly_debt", "Mensualités en cours (DT)", 0, 0)}
          {number("open_credit_lines", "Crédits ouverts", 0, 0)}
          {number("prior_defaults", "Incidents de paiement passés", 0, 0)}
          {number("savings_balance", "Épargne (DT)", 0, 0)}
          </div>
        </fieldset>
        <fieldset className="card">
          <legend>Vous contacter</legend>
          <div className="fields">
          <label>Téléphone<input name="phone" type="tel" autoComplete="tel" pattern="\+?[0-9 .\-]{6,30}" /></label>
          <label>E-mail<input name="email" type="email" autoComplete="email" /></label>
          <label>Numéro de pièce d'identité<input name="national_id" maxLength={30} /></label>
          <p className="muted small full">Seule une empreinte chiffrée est conservée, pour repérer les demandes en double.</p>
          </div>
        </fieldset>
        <SubmitButton label="Déposer ma demande" pending="Envoi…" />
      </form>
    </div>
  );
}
