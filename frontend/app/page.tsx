import Link from "next/link";
import { api, errorCode, errorMessage, LABELS, type Summary } from "@/lib/api";

const PAGE_SIZE = 20;

export default async function Home({ searchParams }: { searchParams: Promise<{ page?: string }> }) {
  const page = Math.max(1, Math.min(Number((await searchParams).page) || 1, 50_000));
  // Une ligne de plus que la page : elle indique s'il existe une page suivante.
  const response = await api(`/applications?limit=${PAGE_SIZE + 1}&offset=${(page - 1) * PAGE_SIZE}`);
  if (!response.ok) {
    return (
      <>
        <h1>Demandes</h1>
        <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>
        <Link href="/login">Se reconnecter</Link>
      </>
    );
  }
  const rows: Summary[] = await response.json();
  return (
    <>
      <h1>Demandes</h1>
      {rows.length === 0 ? (
        <p>Aucune demande sur cette page. <Link href="/new">Analyser une demande</Link></p>
      ) : (
        <div className="table">
          <table>
            <thead><tr><th>Identifiant</th><th>Décision</th><th>Date</th></tr></thead>
            <tbody>
              {rows.slice(0, PAGE_SIZE).map((row) => (
                <tr key={row.application_id}>
                  <td><Link href={`/applications/${row.application_id}`}>{row.application_id}</Link></td>
                  <td className={`badge ${row.decision}`}>{LABELS[row.decision]}</td>
                  <td>{new Date(row.created_at).toLocaleDateString("fr-FR")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <nav aria-label="Pages">
        {page > 1 && <Link href={`/?page=${page - 1}`}>Précédent</Link>}
        {rows.length > PAGE_SIZE && <Link href={`/?page=${page + 1}`}>Suivant</Link>}
      </nav>
    </>
  );
}
