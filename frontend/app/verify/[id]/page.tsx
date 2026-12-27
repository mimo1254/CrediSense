import { API_URL } from "@/lib/api";
import { amount } from "@/lib/dossiers";

type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ seal?: string }> };
type Verification = { valid: boolean; requested_amount: number; term_months: number; approved_on: string };

export const metadata = { title: "Vérifier une offre | CrediSense", robots: { index: false } };

// Page publique, ouverte par le QR code de l'offre.
export default async function Verify({ params, searchParams }: Props) {
  const { id } = await params;
  const { seal = "" } = await searchParams;
  let result: Verification | null = null;
  if (/^[A-Za-z0-9_-]{1,64}$/.test(id) && /^[0-9a-f]{64}$/.test(seal)) {
    const response = await fetch(`${API_URL}/verify/${id}?seal=${seal}`, { cache: "no-store" }).catch(() => null);
    if (!response?.ok) return <p className="notice" role="alert">Vérification indisponible. Réessayez.</p>;
    result = await response.json();
  }
  return (
    <div className="narrow stack">
      <h1>Vérification d’une offre</h1>
      <section className="card">
        {result?.valid ? (
          <>
            <p className="notice info" role="status">Offre authentique : elle correspond au dossier {id}.</p>
            <ul className="evidence">
              <li><strong>Montant</strong>{amount(result.requested_amount)}</li>
              <li><strong>Durée</strong>{result.term_months} mois</li>
              <li><strong>Approuvée le</strong>{new Date(result.approved_on).toLocaleDateString("fr-FR")}</li>
            </ul>
            <p className="muted small gap">Comparez ces valeurs avec le document reçu.</p>
          </>
        ) : (
          <p className="notice" role="alert">Sceau non reconnu : ce document n’est pas confirmé par CrediSense.</p>
        )}
      </section>
    </div>
  );
}
