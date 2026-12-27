import Link from "next/link";
import { api, errorCode, errorMessage, LABELS, type Decision, type Stats, type Summary } from "@/lib/api";

const ORDER: Decision[] = ["approved", "manual_review", "rejected"];
const COLORS: Record<Decision, string> = {
  approved: "var(--ok-ink)",
  manual_review: "var(--wait-ink)",
  rejected: "var(--no-ink)",
};

export default async function Dashboard() {
  const [statsResponse, recentResponse] = await Promise.all([api("/stats"), api("/applications?limit=5")]);
  if (!statsResponse.ok || !recentResponse.ok) {
    const failed = statsResponse.ok ? recentResponse : statsResponse;
    return (
      <div className="narrow stack">
        <h1>Tableau de bord</h1>
        <p className="notice" role="alert">{errorMessage(errorCode(failed))}</p>
        <p><Link href="/login">Se reconnecter</Link></p>
      </div>
    );
  }
  const stats: Stats = await statsResponse.json();
  const recent: Summary[] = await recentResponse.json();
  const share = (n: number) => (stats.total ? (n / stats.total) * 100 : 0);
  const tallest = Math.max(1, ...stats.risk_histogram);
  let start = 0;
  const ring = ORDER.map((d) => {
    const from = start;
    start += share(stats.by_decision[d]);
    return `${COLORS[d]} ${from}% ${start}%`;
  }).join(", ");

  if (stats.total === 0) {
    return (
      <div className="narrow stack">
        <h1>Tableau de bord</h1>
        <div className="card stack">
          <p>Aucun dossier analysé pour le moment. Les chiffres apparaîtront après la première analyse.</p>
          <p><Link href="/new" className="btn">Analyser une demande</Link></p>
        </div>
      </div>
    );
  }

  return (
    <div className="stack">
      <div className="row">
        <h1>Tableau de bord</h1>
        <Link href="/new" className="btn">Analyser une demande</Link>
      </div>

      <dl className="kpis">
        <div className="card"><dt>Dossiers analysés</dt><dd>{stats.total}</dd></div>
        <div className="card"><dt>Approuvés</dt><dd>{Math.round(share(stats.by_decision.approved))} %</dd></div>
        <div className="card"><dt>En examen manuel</dt><dd>{stats.by_decision.manual_review}</dd></div>
        <div className="card"><dt>Risque moyen</dt><dd>{Math.round(stats.average_risk * 100)} %</dd></div>
      </dl>

      <div className="split">
        <section className="card">
          <h2>Répartition des scores de risque</h2>
          <ul className="bars">
            {stats.risk_histogram.map((count, i) => (
              <li key={i} title={`${i * 10} à ${i * 10 + 10} % : ${count} dossier(s)`}>
                <span className="sr-only">{`${i * 10} à ${i * 10 + 10} % : ${count}`}</span>
                <i className={i >= 7 ? "no" : i >= 4 ? "wait" : "ok"} style={{ height: `${(count / tallest) * 100}%` }} />
              </li>
            ))}
          </ul>
          <div className="row muted axis"><span>0 %</span><span>50 %</span><span>100 %</span></div>
        </section>

        <section className="card">
          <h2>Décisions</h2>
          <div className="donut-row">
            <div className="donut" style={{ background: `conic-gradient(${ring})` }} aria-hidden="true" />
            <ul className="legend">
              {ORDER.map((d) => (
                <li key={d}>
                  <Link href={`/applications?decision=${d}`} className={`badge ${d}`}>{LABELS[d]}</Link>
                  <span>{stats.by_decision[d]}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>
      </div>

      <section className="card">
        <div className="row"><h2>Derniers dossiers</h2><Link href="/applications">Tout voir</Link></div>
        <ul className="recent">
          {recent.map((row) => (
            <li key={row.application_id}>
              <Link href={`/applications/${row.application_id}`}>{row.application_id}</Link>
              <span className={`badge ${row.decision}`}>{LABELS[row.decision]}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
