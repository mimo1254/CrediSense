import Link from "next/link";
import { NetworkGraph } from "@/components/network-graph";
import { api, errorCode, errorMessage } from "@/lib/api";
import type { Network } from "@/lib/dossiers";

export default async function NetworkPage() {
  const response = await api("/network");
  if (!response.ok) return <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>;
  const { groups }: Network = await response.json();
  return (
    <div className="stack">
      <h1>Dossiers liés</h1>
      <p className="muted">
        Même téléphone, e-mail, pièce d'identité ou document sur plusieurs demandes. Un lien est un
        point à vérifier, pas une preuve de fraude.
      </p>
      {groups.length === 0 ? (
        <p className="card">Aucun lien détecté entre les dossiers.</p>
      ) : (
        <div className="split">
          <section className="card"><NetworkGraph groups={groups} /></section>
          <section className="card">
            <h2>Liens détectés</h2>
            <ul className="evidence">
              {groups.map((g, i) => (
                <li key={i}>
                  <strong>Même {g.kind}</strong>
                  {g.applications.map((id) => <Link key={id} className="chip" href={`/applications/${id}`}>{id}</Link>)}
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </div>
  );
}
