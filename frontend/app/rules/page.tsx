import Link from "next/link";
import { api, errorCode, errorMessage, type RuleInfo } from "@/lib/api";

const GROUPS = [
  { severity: "knockout", title: "Éliminatoires", note: "Le risque monte à 90 % au moins : refus.", badge: "rejected" },
  { severity: "warn", title: "Alertes", note: "Elles augmentent le risque retenu.", badge: "manual_review" },
  { severity: "info", title: "Informations", note: "Poids faible, à connaître.", badge: "approved" },
] as const;

export default async function Rules() {
  const response = await api("/rules");
  if (!response.ok) {
    return (
      <div className="narrow stack">
        <h1>Règles de politique</h1>
        <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>
        <p><Link href="/login">Se reconnecter</Link></p>
      </div>
    );
  }
  const rules: RuleInfo[] = await response.json();

  return (
    <div className="stack">
      <div>
        <h1>Règles de politique</h1>
        <p className="muted">Elles tournent toujours, à côté du modèle. Examen à partir de 40 % de risque, refus à partir de 70 %.</p>
      </div>
      {GROUPS.map((group) => (
        <section key={group.severity} className="card">
          <div className="row">
            <h2>{group.title}</h2>
            <span className="muted">{group.note}</span>
          </div>
          <ul className="rules">
            {rules.filter((rule) => rule.severity === group.severity).map((rule) => (
              <li key={rule.id}>
                <div>
                  <strong>{rule.title}</strong>
                  <p className="muted">{rule.condition}</p>
                </div>
                <span className={`badge ${group.badge}`}>Poids {rule.weight.toLocaleString("fr-FR")}</span>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
