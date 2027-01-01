import Link from "next/link";
import { notFound } from "next/navigation";
import { staffMessage, transition, uploadPayslip } from "../../actions";
import { Timeline } from "@/components/timeline";
import { Tabs } from "@/components/tabs";
import { InvestigationPanel } from "@/components/investigation";
import { ACTION_LABELS, amount, STAGE_BADGE, STAGE_LABELS, type Dossier } from "@/lib/dossiers";
import { SubmitButton } from "../../submit-button";
import { Pipeline, type Step } from "@/components/pipeline";
import { RiskGauge } from "@/components/risk-gauge";
import { api, errorCode, errorMessage, LABELS, type DocumentCheck } from "@/lib/api";

const TABS: [string, string][] = [["decision", "Décision"], ["enquete", "Enquête"], ["preuves", "Preuves"], ["documents", "Documents"], ["journal", "Journal"]];
const SENT: Record<string, string> = { sent: "envoyé", simulated: "simulé (aucun SMTP configuré)", blocked: "bloqué (destinataire hors liste)", failed: "échec", pending: "en attente" };

type Props = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ error?: string; signals?: string; tab?: string; sent?: string }>;
};

const money = (n: number | null) => (n === null ? "non lu" : `${n.toLocaleString("fr-FR")} DT`);

export default async function Detail({ params, searchParams }: Props) {
  const { id } = await params;
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(id)) notFound();
  const { error, signals, sent, tab: asked } = await searchParams;
  const tab = TABS.find(([key]) => key === asked)?.[0] ?? "decision";
  const [response, checksResponse] = await Promise.all([
    api(`/dossiers/${id}`),
    api(`/applications/${id}/documents`),
  ]);
  if (response.status === 404) notFound();
  if (!response.ok) return <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>;
  const dossier: Dossier = await response.json();
  const d = dossier.decision;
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
        <span className={`badge ${STAGE_BADGE[dossier.stage]}`}>{STAGE_LABELS[dossier.stage]}</span>
      </div>
      <p className="muted">
        {dossier.applicant_name}, {amount(dossier.requested_amount)} sur {dossier.term_months} mois.
        Recommandation du moteur : <span className={`badge ${d.decision}`}>{LABELS[d.decision]}</span>
      </p>
      {message && <p className="notice" role="alert">{message}</p>}
      {(dossier.stage === "approved" || dossier.stage === "disbursed") && (
        <p><a className="btn ghost" href={`/offer/${id}`}>Télécharger l’offre (PDF)</a></p>
      )}
      <Tabs base={`/applications/${id}`} current={tab} tabs={TABS} />

      {tab === "decision" && <>
      <div className="split">
        <section className="card">
          <h2>Décision humaine</h2>
          {dossier.next_stages.length === 0 ? (
            <p className="muted gap">
              {dossier.stage === "committee" || dossier.stage === "approved"
                ? "En attente d'un responsable."
                : "Dossier clos."}
            </p>
          ) : (
            <form action={transition.bind(null, id)} className="grid gap">
              <label className="full">
                Justification
                <textarea name="comment" rows={3} maxLength={1000} />
                {dossier.comment_required.length > 0 && (
                  <span className="muted small">
                    Obligatoire pour : {dossier.comment_required.map((s) => ACTION_LABELS[s].toLowerCase()).join(", ")}.
                  </span>
                )}
              </label>
              <div className="actions full">
                {dossier.next_stages.map((stage, i) => (
                  <button key={stage} name="to" value={stage} className={i === 0 ? "btn" : "btn ghost"}>
                    {ACTION_LABELS[stage]}
                  </button>
                ))}
              </div>
            </form>
          )}
        </section>
        <section className="card">
          <h2>Copilote</h2>
          <p className="gap">{dossier.copilot.summary}</p>
          <details className="ask gap" open>
            <summary>Que faire maintenant ?</summary>
            <p>{dossier.copilot.next_action}</p>
          </details>
          <details className="ask">
            <summary>Pourquoi cette recommandation ?</summary>
            <ul>{d.reasons.map((reason, i) => <li key={i}>{reason}</li>)}</ul>
          </details>
          <details className="ask">
            <summary>Que dire au demandeur ?</summary>
            <p>« {dossier.copilot.client_message} »</p>
          </details>
          {dossier.links.length > 0 && (
            <ul className="evidence">
              {dossier.links.map((l) => (
                <li key={l.application_id}>
                  <Link href={`/applications/${l.application_id}`}>{l.application_id}</Link> partage : {l.kinds.join(", ")}
                </li>
              ))}
            </ul>
          )}
          <p className="muted small gap">Résumé à base de règles, sans modèle de langage.</p>
        </section>
      </div>
      </>}

      {tab === "enquete" && (
        <InvestigationPanel id={id} result={dossier.investigation} sent={sent === "1"}
          closed={dossier.stage === "rejected" || dossier.stage === "disbursed"} />
      )}

      {tab === "preuves" && <>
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
      </>}

      {tab === "documents" && (
        <section className="card">
          <h2>Fiche de paie</h2>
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
      )}

      {tab === "journal" && <>
      {dossier.notifications.length > 0 && (
        <section className="card">
          <h2>E-mails au demandeur</h2>
          <ul className="evidence">
            {dossier.notifications.map((n, i) => <li key={i}><strong>{n.subject}</strong>{SENT[n.status] ?? n.status}</li>)}
          </ul>
        </section>
      )}
      <section className="card">
        <h2>Journal du dossier</h2>
        <Timeline events={dossier.events} staff />
        <form action={staffMessage.bind(null, id)} className="grid gap">
          <label className="full">Note ou message<textarea name="text" rows={3} maxLength={1000} required /></label>
          <label className="check full"><input type="checkbox" name="visible" /> Visible par le demandeur</label>
          <SubmitButton label="Ajouter au journal" pending="Envoi…" />
        </form>
      </section>
      </>}
    </div>
  );
}
