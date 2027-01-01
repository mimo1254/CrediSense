import Link from "next/link";
import { notFound } from "next/navigation";
import { clientMessage, clientUpload } from "../../actions";
import { SubmitButton } from "../../submit-button";
import { Pipeline, type Step } from "@/components/pipeline";
import { Timeline } from "@/components/timeline";
import { api, errorCode, errorMessage } from "@/lib/api";
import { amount, STAGE_BADGE, STAGE_LABELS, type ClientDossier, type Stage } from "@/lib/dossiers";

type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ error?: string; sent?: string }> };
const PATH: Stage[] = ["verification", "decision", "approved", "disbursed"];

export default async function ClientDetail({ params, searchParams }: Props) {
  const { id } = await params;
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(id)) notFound();
  const { error, sent } = await searchParams;
  const response = await api(`/client/applications/${id}`);
  if (response.status === 404) notFound();
  if (!response.ok) return <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>;
  const d: ClientDossier = await response.json();
  const reached = PATH.indexOf(d.stage === "committee" ? "decision" : d.stage);
  const steps: Step[] =
    d.stage === "rejected"
      ? [{ title: "Demande refusée", detail: "Contactez votre conseiller pour en connaître les raisons", state: "warn" }]
      : PATH.map((stage, i) => ({
          title: STAGE_LABELS[stage],
          detail: i === reached ? "Étape en cours" : i < reached ? "Terminée" : "À venir",
          state: i < reached || d.stage === "disbursed" ? "done" : "idle",
        }));
  const message = errorMessage(error);
  const closed = d.stage === "rejected" || d.stage === "disbursed";

  return (
    <div className="stack">
      <p><Link href="/espace">Retour à mes demandes</Link></p>
      <div className="row">
        <h1>{amount(d.requested_amount)} sur {d.term_months} mois</h1>
        <span className={`badge ${STAGE_BADGE[d.stage]}`}>{STAGE_LABELS[d.stage]}</span>
      </div>
      {message && <p className="notice" role="alert">{message}</p>}
      {sent && <p className="notice info" role="status">Envoyé.</p>}
      {d.awaiting_reply && (
        <p className="notice" role="status">Des questions attendent votre réponse. <a href="#reponse">Répondre</a></p>
      )}
      {(d.stage === "approved" || d.stage === "disbursed") && (
        <p><a className="btn" href={`/offer/${d.application_id}`}>Télécharger mon offre (PDF)</a></p>
      )}
      <div className="split">
        <section className="card">
          <h2>Avancement</h2>
          <Pipeline steps={steps} />
        </section>
        <section className="card">
          <h2>Fiche de paie</h2>
          <p className="muted">{d.documents ? `${d.documents} document(s) reçu(s).` : "Aucun document reçu."}</p>
          {!closed && (
            <form action={clientUpload.bind(null, d.application_id)} className="grid gap">
              <label className="full">PDF, 2 Mo maximum<input type="file" name="file" accept="application/pdf" required /></label>
              <SubmitButton label="Envoyer le document" pending="Envoi…" />
            </form>
          )}
        </section>
      </div>
      <section className="card">
        <h2>Suivi et messages</h2>
        <Timeline events={d.events} />
        <form id="reponse" action={clientMessage.bind(null, d.application_id)} className="grid gap">
          <label className="full">{d.awaiting_reply ? "Votre réponse" : "Votre message"}<textarea name="text" rows={3} maxLength={1000} required /></label>
          <SubmitButton label="Envoyer le message" pending="Envoi…" />
        </form>
      </section>
    </div>
  );
}
