import Link from "next/link";

export default function NotFound() {
  return (
    <div className="narrow stack">
      <h1>Page ou dossier introuvable</h1>
      <p><Link href="/applications">Voir les demandes</Link></p>
    </div>
  );
}
