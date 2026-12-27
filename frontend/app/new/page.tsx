import { ApplicationForm } from "./application-form";

export default function New() {
  return (
    <div className="stack">
      <div>
        <h1>Nouvelle demande</h1>
        <p className="muted">Utilisez des données fictives uniquement.</p>
      </div>
      <ApplicationForm />
    </div>
  );
}
