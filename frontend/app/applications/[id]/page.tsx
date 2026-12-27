import { notFound } from "next/navigation";
import { uploadPayslip } from "../../actions";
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

  return (
    <>
      <h1>
        {d.application_id} : <span className={d.decision}>{LABELS[d.decision]}</span>
      </h1>
      <p>
        Risque du modèle : <strong>{Math.round(d.risk_assessment.risk_score * 100)} %</strong>
        <span className="muted"> ({d.risk_assessment.model_used === "none" ? "règles de repli" : "modèle ML"})</span>
      </p>
      <h2>Rapport</h2>
      <p className="report">{d.report}</p>
      {d.degraded && <p className="muted">Rapport généré sans LLM.</p>}
      <h2>Raisons</h2>
      <ul>{d.reasons.map((reason, i) => <li key={i}>{reason}</li>)}</ul>
      {d.rule_hits.length > 0 && (
        <>
          <h2>Preuves</h2>
          <ul>{d.rule_hits.map((hit, i) => <li key={i}><strong>{hit.title}</strong> : {hit.evidence}</li>)}</ul>
        </>
      )}
      <h2>Contrôler une fiche de paie</h2>
      {message && <p className="notice" role="alert">{message}</p>}
      {signals !== undefined && (
        <p className="notice" role="status">
          {signals === "0" ? "Document contrôlé : aucun signal." : "Document contrôlé : signaux détectés. Les signaux forts figurent dans les preuves."}
        </p>
      )}
      <form action={uploadPayslip.bind(null, d.application_id)} className="grid">
        <label>Fiche de paie (PDF, 2 Mo maximum)<input type="file" name="file" accept="application/pdf" required /></label>
        <button className="full">Contrôler</button>
      </form>
    </>
  );
}
