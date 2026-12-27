import Link from "next/link";
import { api, errorCode, errorMessage, LABELS, type Decision, type Summary } from "@/lib/api";

const PAGE_SIZE = 20;
const FILTERS: (Decision | "")[] = ["", "approved", "manual_review", "rejected"];

type Search = { page?: string; decision?: string; q?: string; view?: string };

export default async function Applications({ searchParams }: { searchParams: Promise<Search> }) {
  const params = await searchParams;
  const page = Math.max(1, Math.min(Math.trunc(Number(params.page)) || 1, 50_000));
  const decision = FILTERS.find((f) => f === params.decision) ?? "";
  const q = /^[A-Za-z0-9_-]{1,64}$/.test(params.q ?? "") ? params.q! : "";

  const board = params.view === "board";
  const filters = new URLSearchParams();
  if (decision) filters.set("decision", decision);
  if (q) filters.set("q", q);
  if (board) filters.set("view", "board");
  const href = (changes: Record<string, string>) => {
    const next = new URLSearchParams(filters);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    return `/applications?${next}`;
  };

  // Une ligne de plus que la page : elle indique s'il existe une page suivante.
  const query = new URLSearchParams(filters);
  query.delete("view");
  query.set("limit", String(PAGE_SIZE + 1));
  query.set("offset", String((page - 1) * PAGE_SIZE));
  const response = await api(`/applications?${query}`);
  if (!response.ok) {
    return (
      <div className="narrow stack">
        <h1>Demandes</h1>
        <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>
        <p><Link href="/login">Se reconnecter</Link></p>
      </div>
    );
  }
  const rows: Summary[] = await response.json();

  return (
    <div className="stack">
      <div className="row">
        <h1>Demandes</h1>
        <Link href="/new" className="btn">Analyser une demande</Link>
      </div>
      <div className="row">
        <nav className="pills" aria-label="Filtrer par décision">
          {FILTERS.map((f) => (
            <Link key={f || "all"} href={href({ decision: f })} aria-current={f === decision ? "true" : undefined}>
              {f ? LABELS[f] : "Toutes"}
            </Link>
          ))}
        </nav>
        <nav className="pills" aria-label="Affichage">
          <Link href={href({ view: "" })} aria-current={board ? undefined : "true"}>Tableau</Link>
          <Link href={href({ view: "board" })} aria-current={board ? "true" : undefined}>Colonnes</Link>
        </nav>
        <form className="search" role="search">
          {board && <input type="hidden" name="view" value="board" />}
          {decision && <input type="hidden" name="decision" value={decision} />}
          <input name="q" defaultValue={q} placeholder="Identifiant du dossier" aria-label="Identifiant du dossier" maxLength={64} />
          <button className="btn ghost">Chercher</button>
        </form>
      </div>
      {rows.length === 0 ? (
        <p className="card">Aucun dossier ne correspond. Changez de filtre ou analysez une nouvelle demande.</p>
      ) : board ? (
        <div className="board">
          {FILTERS.filter((f): f is Decision => f !== "" && (!decision || f === decision)).map((column) => {
            const cards = rows.slice(0, PAGE_SIZE).filter((row) => row.decision === column);
            return (
              <section key={column} className="card">
                <div className="row"><span className={`badge ${column}`}>{LABELS[column]}</span><strong>{cards.length}</strong></div>
                <ul>
                  {cards.map((row) => (
                    <li key={row.application_id}>
                      <Link href={`/applications/${row.application_id}`}>
                        <strong>{row.application_id}</strong>
                        <span className="score">
                          <span><i style={{ width: `${row.risk_score * 100}%` }} /></span>
                          {Math.round(row.risk_score * 100)} %
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
                {cards.length === 0 && <p className="muted gap small">Aucun dossier sur cette page.</p>}
              </section>
            );
          })}
        </div>
      ) : (
        <div className="card table" style={{ paddingInline: 0 }}>
          <table>
            <thead><tr><th>Identifiant</th><th>Décision</th><th>Risque</th><th>Date</th></tr></thead>
            <tbody>
              {rows.slice(0, PAGE_SIZE).map((row) => (
                <tr key={row.application_id}>
                  <td><Link href={`/applications/${row.application_id}`}>{row.application_id}</Link></td>
                  <td><span className={`badge ${row.decision}`}>{LABELS[row.decision]}</span></td>
                  <td>
                    <span className="score">
                      <span><i style={{ width: `${row.risk_score * 100}%` }} /></span>
                      {Math.round(row.risk_score * 100)} %
                    </span>
                  </td>
                  <td>{new Date(row.created_at).toLocaleDateString("fr-FR")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <nav className="pages" aria-label="Pages">
        {page > 1 && <Link className="btn ghost" href={href({ page: String(page - 1) })}>Précédent</Link>}
        {rows.length > PAGE_SIZE && <Link className="btn ghost" href={href({ page: String(page + 1) })}>Suivant</Link>}
      </nav>
    </div>
  );
}
