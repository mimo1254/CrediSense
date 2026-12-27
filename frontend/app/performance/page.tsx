import { api, errorCode, errorMessage } from "@/lib/api";
import { STAGE_LABELS, type Performance } from "@/lib/dossiers";

export default async function PerformancePage() {
  const response = await api("/performance");
  if (!response.ok) return <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>;
  const { stages, closed, agreement_rate }: Performance = await response.json();
  const late = stages.reduce((sum, s) => sum + s.overdue, 0);
  const max = Math.max(1, ...stages.map((s) => s.count));
  return (
    <div className="stack">
      <h1>Performance</h1>
      <dl className="kpis">
        <div className="card"><dt>Dossiers clos</dt><dd>{closed}</dd></div>
        <div className="card"><dt>Étapes en retard</dt><dd>{late}</dd></div>
        <div className="card">
          <dt>Accord humain avec la recommandation</dt>
          <dd>{agreement_rate === null ? "—" : `${Math.round(agreement_rate * 100)} %`}</dd>
        </div>
      </dl>
      <div className="card table" style={{ paddingInline: 0 }}>
        <table>
          <thead><tr><th>Étape</th><th>Dossiers</th><th>Temps moyen</th><th>Délai visé</th><th>En retard</th></tr></thead>
          <tbody>
            {stages.map((s) => (
              <tr key={s.stage}>
                <td>{STAGE_LABELS[s.stage]}</td>
                <td><span className="score"><span><i style={{ width: `${(s.count / max) * 100}%` }} /></span>{s.count}</span></td>
                <td>{s.sla_hours && s.count ? `${Math.round(s.average_hours)} h` : "—"}</td>
                <td>{s.sla_hours ? `${s.sla_hours} h` : "—"}</td>
                <td>{s.overdue ? <span className="badge rejected">{s.overdue}</span> : "0"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
