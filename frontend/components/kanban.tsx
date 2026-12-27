import Link from "next/link";
import { api, errorCode, errorMessage } from "@/lib/api";
import { amount, STAGE_BADGE, STAGE_LABELS, STAGES, type Card } from "@/lib/dossiers";

export async function Kanban({ views }: { views: React.ReactNode }) {
  const response = await api("/dossiers");
  if (!response.ok) return <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>;
  const cards: Card[] = await response.json();
  return (
    <div className="stack">
      <div className="row"><h1>Demandes</h1>{views}</div>
      <div className="kanban">
        {STAGES.map((stage) => {
          const here = cards.filter((c) => c.stage === stage);
          return (
            <section key={stage} className="card">
              <div className="row"><span className={`badge ${STAGE_BADGE[stage]}`}>{STAGE_LABELS[stage]}</span><strong>{here.length}</strong></div>
              <ul>
                {here.map((c) => (
                  <li key={c.application_id}>
                    <Link href={`/applications/${c.application_id}`} className={c.overdue ? "late" : undefined}>
                      <strong>{c.applicant_name}</strong>
                      <span>{amount(c.requested_amount)}</span>
                      <span className="muted small">
                        {c.application_id}, risque {Math.round(c.risk_score * 100)} %
                        {c.links > 0 ? `, ${c.links} lié(s)` : ""}
                        {c.overdue ? ", en retard" : ""}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </div>
  );
}
