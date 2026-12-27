import Link from "next/link";
import { notFound } from "next/navigation";
import { uploadPayslip } from "../../actions";
import { SubmitButton } from "../../submit-button";
import { Pipeline, type Step } from "@/components/pipeline";
import { RiskGauge } from "@/components/risk-gauge";
import { api, errorCode, errorMessage, LABELS, type CreditDecision, type DocumentCheck } from "@/lib/api";

type Props = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ error?: string; signals?: string }>;
};

const money = (n: number | null) => (n === null ? "non lu" : `${n.toLocaleString("fr-FR")} DT`);

export default async function Detail({ params, searchParams }: Props) {
  const { id } = await params;
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(id)) notFound();
  const { error, signals } = await searchParams;
  const [response, checksResponse] = await Promise.all([
    api(`/applications/${id}`),
    api(`/applications/${id}/documents`),
  ]);
  if (response.status === 404) notFound();
  if (!response.ok) return <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>;
  const { decision: d }: { decision: CreditDecision } = await response.json();
  const checks: DocumentCheck[] | null = checksResponse.ok ? await checksResponse.json() : null;
  const message = errorMessage(error);
  const rules = d.rule_hits.filter((hit) => !hit.id.startsWith("DOC_"));
  const alerts = checks?.flatMap((c) => c.signals) ?? [];

  const steps: Step[] = [
    {
      title: "Score de risque",
      detail: d.risk_assessment.model_used === "none" ? "Règles de repli" : "Modèle d'apprentissage",
      state: "done",
    },
    { title: "Règles de politique", detail: rules.length ? `${rules.length} déclenchée(s)` : "Aucune déclenchée", state: rules.length ? "warn" : "done" },
    { title: "Rapport", detail: d.degraded ? "Texte déterministe, sans modèle de langage" : "Rédigé par le modèle de langage", state: "done" },
    !checks
      ? { title: "Fiche de paie", detail: "Historique indisponible", state: "idle" }
      : checks.length === 0
        ? { title: "Fiche de paie", detail: "Pas encore contrôlée", state: "idle" }
        : { title: "Fiche de paie", detail: alerts.length ? `${alerts.length} signal(aux)` : "Aucun signal", state: alerts.length ? "warn" : "done" },
  ];

  return (
    <div className="stack">
      <p><Link href="/applications">Retour aux demandes</Link></p>
      <div className="row">
        <h1>{d.application_id}</h1>
        <span className={`badge ${d.decision}`}>{LABELS[d.decision]}</span>
      </div>

      <div className="split">
        <section className="card">
          <RiskGauge score={d.risk_assessment.risk_score} />
          <p className="row confidence"><span className="muted">Confiance de la décision</span><strong>{Math.round(d.confidence * 100)} %</strong></p>
          <span className="score wide"><span><i style={{ width: `${d.confidence * 100}%` }} /></span></span>
        </section>
        <section className="card">
          <h2>Étapes du dossier</h2>
          <Pipeline steps={steps} />
        </section>
      </div>

      <div className="split">
        <section className="card">
          <h2>Preuves</h2>
          {d.rule_hits.length > 0 ? (
            <ul className="evidence">
              {d.rule_hits.map((hit, i) => <li key={i}><strong>{hit.title}</strong>{hit.evidence}</li>)}
            </ul>
          ) : (
            <p className="muted gap">Aucune règle ni alerte déclenchée.</p>
          )}
          <h3 className="gap">Raisons</h3>
          <ul>{d.reasons.map((reason, i) => <li key={i}>{reason}</li>)}</ul>
          <h3 className="gap">Rapport</h3>
          <p className="report">{d.report}</p>
        </section>

        <section className="card">
          <h2>Fiche de paie</h2>
          {message && <p className="notice" role="alert">{message}</p>}
          {signals !== undefined && (
            <p className={signals === "0" ? "notice info" : "notice"} role="status">
              {signals === "0" ? "Document contrôlé : aucun signal." : "Document contrôlé : des signaux ont été détectés."}
            </p>
          )}
          {checks?.map((check, i) => (
            <div key={i} className="gap">
              <div className="compare">
                <div><strong>{money(check.declared_income)}</strong><span>revenu déclaré</span></div>
                <div className={check.signals.some((s) => s.severity === "warn") ? "flag" : undefined}>
                  <strong>{money(check.fields.net_salary)}</strong><span>net lu sur la fiche</span>
                </div>
              </div>
              <ul className="evidence">
                {check.signals.map((s) => <li key={s.id}><strong>{s.title}</strong>{s.evidence}</li>)}
              </ul>
            </div>
          ))}
          <form action={uploadPayslip.bind(null, d.application_id)} className="grid gap">
            <label className="full">PDF, 2 Mo maximum<input type="file" name="file" accept="application/pdf" required /></label>
            <SubmitButton label="Contrôler le document" pending="Contrôle en cours…" />
          </form>
        </section>
      </div>
    </div>
  );
}
