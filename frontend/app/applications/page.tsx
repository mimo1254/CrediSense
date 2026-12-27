import Link from "next/link";
import { api, errorCode, errorMessage, LABELS, type Summary } from "@/lib/api";

const PAGE_SIZE = 20;

export default async function Applications({ searchParams }: { searchParams: Promise<{ page?: string }> }) {
  const page = Math.max(1, Math.min(Math.trunc(Number((await searchParams).page)) || 1, 50_000));
  // Une ligne de plus que la page : elle indique s'il existe une page suivante.
  const response = await api(`/applications?limit=${PAGE_SIZE + 1}&offset=${(page - 1) * PAGE_SIZE}`);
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
    <div className="narrow stack">
      <div className="row">
        <h1>Demandes</h1>
        <Link href="/new" className="btn">Analyser une demande</Link>
      </div>
      {rows.length === 0 ? (
        <p className="card">Aucune demande sur cette page. Analysez-en une pour voir sa décision ici.</p>
      ) : (
        <div className="card table" style={{ paddingInline: 0 }}>
          <table>
            <thead><tr><th>Identifiant</th><th>Décision</th><th>Date</th></tr></thead>
            <tbody>
              {rows.slice(0, PAGE_SIZE).map((row) => (
                <tr key={row.application_id}>
                  <td><Link href={`/applications/${row.application_id}`}>{row.application_id}</Link></td>
                  <td><span className={`badge ${row.decision}`}>{LABELS[row.decision]}</span></td>
                  <td>{new Date(row.created_at).toLocaleDateString("fr-FR")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <nav className="pages" aria-label="Pages">
        {page > 1 && <Link className="btn ghost" href={`/applications?page=${page - 1}`}>Précédent</Link>}
        {rows.length > PAGE_SIZE && <Link className="btn ghost" href={`/applications?page=${page + 1}`}>Suivant</Link>}
      </nav>
    </div>
  );
}
