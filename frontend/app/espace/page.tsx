import Link from "next/link";
import { api, errorCode, errorMessage } from "@/lib/api";
import { amount, STAGE_BADGE, STAGE_LABELS, when, type ClientDossier } from "@/lib/dossiers";

export default async function ClientSpace() {
  const response = await api("/client/applications");
  if (!response.ok) return <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>;
  const dossiers: ClientDossier[] = await response.json();
  return (
    <div className="narrow stack">
      <div className="row">
        <h1>Mes demandes</h1>
        <Link href="/espace/nouvelle" className="btn">Déposer une demande</Link>
      </div>
      {dossiers.length === 0 ? (
        <p className="card">Vous n'avez pas encore de demande. Le dépôt prend quelques minutes.</p>
      ) : (
        dossiers.map((d) => (
          <Link key={d.application_id} href={`/espace/${d.application_id}`} className="card row plain">
            <span>
              <strong>{amount(d.requested_amount)} sur {d.term_months} mois</strong>
              <span className="muted small block">{d.application_id}, déposée le {when(d.created_at)}</span>
            </span>
            <span className={`badge ${STAGE_BADGE[d.stage]}`}>{STAGE_LABELS[d.stage]}</span>
          </Link>
        ))
      )}
    </div>
  );
}
