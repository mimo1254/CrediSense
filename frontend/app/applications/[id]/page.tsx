import Link from "next/link";
import { notFound } from "next/navigation";
import { uploadPayslip } from "../../actions";
import { SubmitButton } from "../../submit-button";
import { api, errorCode, errorMessage, LABELS, type CreditDecision } from "@/lib/api";

type Props = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ error?: string; signals?: string }>;
};

export default async function Detail({ params, searchParams }: Props) {
  const { id } = await params;
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(id)) notFound();
  const { error, signals } = await searchParams;
  const response = await api(`/applications/${id}`);
  if (response.status === 404) notFound();
  if (!response.ok) return <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>;
  const { decision: d }: { decision: CreditDecision } = await response.json();
  const message = errorMessage(error);
  const score = Math.round(d.risk_assessment.risk_score * 100);

  return (
    <div className="stack">
      <p><Link href="/applications">Retour aux demandes</Link></p>
      <div className="row">
        <h1>{d.application_id}</h1>
        <span className={`badge ${d.decision}`}>{LABELS[d.decision]}</span>
      </div>

      <section className="card">
        <h2>Risque du modèle : {score} %</h2>
        <div className="meter" role="img" aria-label={`Risque ${score} sur 100. Examen manuel à partir de 40, refus à partir de 70.`}>
          <i style={{ width: `${score}%` }} />
          <b style={{ left: "40%" }}><span>examen 40 %</span></b>
          <b style={{ left: "70%" }}><span>refus 70 %</span></b>
        </div>
        <p className="muted">
          {d.risk_assessment.model_used === "none" ? "Calculé par les règles de repli." : "Calculé par le modèle d'apprentissage."}
          {" "}La décision combine ce score avec les règles et les documents.
        </p>
      </section>

      <div className="split">
        <section className="card">
          <h2>Preuves</h2>
          {d.rule_hits.length > 0 ? (
            <ul className="evidence">
              {d.rule_hits.map((hit, i) => <li key={i}><strong>{hit.title}</strong>{hit.evidence}</li>)}
            </ul>
          ) : (
            <p className="muted" style={{ marginTop: "0.75rem" }}>Aucune règle ni alerte déclenchée.</p>
          )}
          <h3 style={{ marginTop: "1.5rem" }}>Raisons</h3>
          <ul>{d.reasons.map((reason, i) => <li key={i}>{reason}</li>)}</ul>
        </section>

        <div className="stack">
          <section className="card">
            <h2>Contrôler une fiche de paie</h2>
            {message && <p className="notice" role="alert">{message}</p>}
            {signals !== undefined && (
              <p className={signals === "0" ? "notice info" : "notice"} role="status">
                {signals === "0" ? "Document contrôlé : aucun signal." : "Document contrôlé : signaux détectés. Les signaux forts figurent dans les preuves."}
              </p>
            )}
            <form action={uploadPayslip.bind(null, d.application_id)} className="grid" style={{ marginTop: "1rem" }}>
              <label className="full">Fiche de paie (PDF, 2 Mo maximum)<input type="file" name="file" accept="application/pdf" required /></label>
              <SubmitButton label="Contrôler le document" pending="Contrôle en cours…" />
            </form>
          </section>
          <section className="card">
            <h2>Rapport</h2>
            <p className="report">{d.report}</p>
            {d.degraded && <p className="muted" style={{ marginTop: "0.75rem" }}>Rapport généré sans modèle de langage.</p>}
          </section>
        </div>
      </div>
    </div>
  );
}
