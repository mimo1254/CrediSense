import Link from "next/link";
import { api, errorCode, errorMessage } from "@/lib/api";

type Scores = { auc: number; average_precision: number; brier: number };
type Card = {
  trained_at: string; data_source: "kaggle" | "synthetic"; train_size: number; test_size: number;
  default_rate: number; served: Scores; calibrated: boolean; brier_baseline: number;
  thresholds: { threshold: number; precision: number; recall: number; flagged_share: number; cost_per_application: number }[];
  recommended_threshold: number;
  reliability: { predicted: number; observed: number; count: number }[];
  importances: Record<string, number>;
};
type Status = {
  card: Card | null; sample_size: number; min_sample: number;
  drift: { feature: string; psi: number; status: "stable" | "watch" | "drift" }[];
};

const NAMES: Record<string, string> = {
  applicant_age: "Âge", monthly_income: "Revenu mensuel", requested_amount: "Montant demandé",
  term_months: "Durée", months_employed: "Ancienneté", existing_monthly_debt: "Dettes mensuelles",
  open_credit_lines: "Crédits ouverts", prior_defaults: "Incidents passés", savings_balance: "Épargne",
  debt_to_income: "Taux d’endettement", loan_to_income: "Montant / revenu annuel",
  estimated_installment: "Mensualité estimée", savings_to_income: "Épargne / revenu", risk_score: "Score de risque",
};
const DRIFT = { stable: ["approved", "Stable"], watch: ["manual_review", "À surveiller"], drift: ["rejected", "Dérive"] } as const;
const pct = (n: number) => `${Math.round(n * 100)} %`;
const num = (n: number) => n.toLocaleString("fr-FR", { maximumFractionDigits: 3 });

export default async function Model() {
  const response = await api("/model");
  if (!response.ok) {
    return (
      <div className="narrow stack">
        <h1>Modèle</h1>
        <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>
        <p><Link href="/login">Se reconnecter</Link></p>
      </div>
    );
  }
  const { card, drift, sample_size, min_sample }: Status = await response.json();
  if (!card) {
    return (
      <div className="narrow stack">
        <h1>Modèle</h1>
        <p className="notice">Aucune fiche : lancez <code>python -m app.ml.train</code> puis redémarrez l’API.</p>
      </div>
    );
  }
  const weights = Object.entries(card.importances).sort((a, b) => b[1] - a[1]).slice(0, 8);

  return (
    <div className="stack">
      <div>
        <h1>Le modèle, mesuré</h1>
        <p className="muted">
          Entraîné sur {card.train_size} dossiers {card.data_source === "synthetic" ? "synthétiques (fictifs)" : "publics (Kaggle)"},
          mesuré sur {card.test_size} dossiers qu’il n’a jamais vus. Taux de défaut : {pct(card.default_rate)}.
        </p>
      </div>
      <div className="compare">
        <div><strong>{num(card.served.auc)}</strong><span>AUC : classe-t-il un défaillant au-dessus d’un bon payeur ? (0,5 = hasard)</span></div>
        <div><strong>{num(card.served.average_precision)}</strong><span>Précision moyenne (hasard : {num(card.default_rate)})</span></div>
        <div><strong>{num(card.served.brier)}</strong><span>Erreur de probabilité, Brier (sans modèle : {num(card.brier_baseline)})</span></div>
      </div>

      <section className="card">
        <h2>Calibration : « 20 % de risque » veut-il dire 20 % ?</h2>
        <p className="muted gap">{card.calibrated ? "Une correction de Platt est appliquée." : "Aucune correction : elle n’améliorait pas nettement la validation."} Les tranches avec peu de dossiers sont peu fiables.</p>
        <div className="scroll"><table>
          <thead><tr><th>Risque annoncé</th><th>Défauts observés</th><th>Dossiers</th></tr></thead>
          <tbody>{card.reliability.map((b) => <tr key={b.predicted}><td>{pct(b.predicted)}</td><td>{pct(b.observed)}</td><td>{b.count}</td></tr>)}</tbody>
        </table></div>
      </section>

      <section className="card">
        <h2>Choix du seuil d’alerte</h2>
        <p className="muted gap">
          Hypothèse : manquer un défaut coûte 5 fois plus qu’une fausse alerte. Seuil conseillé (choisi sur la
          validation) : {pct(card.recommended_threshold)}. Mesuré sur le test, un seuil voisin peut coûter un peu moins : cet écart est l’incertitude normale. Ce tableau informe ; il ne modifie pas la politique de décision.
        </p>
        <div className="scroll"><table>
          <thead><tr><th>Seuil</th><th>Alertes justes</th><th>Défauts repérés</th><th>Dossiers signalés</th><th>Coût moyen</th></tr></thead>
          <tbody>{card.thresholds.map((r) => (
            <tr key={r.threshold} className={r.threshold === card.recommended_threshold ? "picked" : undefined}>
              <td>{pct(r.threshold)}</td><td>{pct(r.precision)}</td><td>{pct(r.recall)}</td><td>{pct(r.flagged_share)}</td><td>{num(r.cost_per_application)}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </section>

      <div className="split">
        <section className="card">
          <h2>Ce qui pèse dans le modèle</h2>
          <ul className="rules">
            {weights.map(([name, value]) => (
              <li key={name}>
                <span>{NAMES[name] ?? name}</span>
                <span className="score"><span><i style={{ width: pct(value / weights[0][1]) }} /></span> {pct(value)}</span>
              </li>
            ))}
          </ul>
        </section>
        <section className="card">
          <h2>Dérive des demandes reçues</h2>
          {drift.length === 0 ? (
            <p className="muted gap">Pas assez de dossiers pour conclure : {sample_size} sur {min_sample} nécessaires.</p>
          ) : (
            <ul className="rules">
              {drift.map((d) => (
                <li key={d.feature}>
                  <span>{NAMES[d.feature] ?? d.feature}</span>
                  <span className={`badge ${DRIFT[d.status][0]}`}>{DRIFT[d.status][1]} ({num(d.psi)})</span>
                </li>
              ))}
            </ul>
          )}
          <p className="muted small gap">Indice PSI : compare les demandes reçues à celles de l’entraînement.</p>
        </section>
      </div>
    </div>
  );
}
