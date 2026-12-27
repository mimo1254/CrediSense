import type { Metadata } from "next";
import { Bricolage_Grotesque, Figtree } from "next/font/google";
import Link from "next/link";
import { NavLink } from "@/components/nav-link";
import { Background3D } from "@/components/background-3d";
import { cookies } from "next/headers";
import { logout } from "./actions";
import { apiHealthy, COOKIE } from "@/lib/api";
import "./globals.css";

const display = Bricolage_Grotesque({ subsets: ["latin"], variable: "--font-display" });
const body = Figtree({ subsets: ["latin"], variable: "--font-body" });

export const metadata: Metadata = {
  title: "CrediSense : décisions de crédit qui montrent leurs preuves",
  description: "Score de risque, règles de politique et contrôle de fiche de paie, avec la preuve de chaque alerte.",
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const signedIn = (await cookies()).has(COOKIE);
  const online = signedIn && (await apiHealthy());
  return (
    <html lang="fr" className={`${display.variable} ${body.variable}`}>
      <body>
        <Background3D />
        <header className="topbar">
          <div>
            <Link href="/" className="brand">
              <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true">
                <circle cx="12" cy="12" r="11" fill="#c9f26b" />
                <path d="M7 12.5l3.2 3.2L17 9" fill="none" stroke="#112a25" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              CrediSense
            </Link>
            <nav aria-label="Principale">
              {signedIn ? (
                <>
                  <span className={online ? "status on" : "status"}>{online ? "API en ligne" : "API hors ligne"}</span>
                  <NavLink href="/dashboard">Tableau de bord</NavLink>
                  <NavLink href="/applications">Demandes</NavLink>
                  <NavLink href="/rules">Règles</NavLink>
                  <Link href="/new" className="cta">Nouvelle demande</Link>
                  <form action={logout}><button>Se déconnecter</button></form>
                </>
              ) : (
                <Link href="/login" className="cta">Se connecter</Link>
              )}
            </nav>
          </div>
        </header>
        <main>{children}</main>
        <footer className="footer">
          <p><strong>CrediSense</strong> Projet de démonstration sur données fictives.</p>
          {signedIn && (
            <nav aria-label="Pied de page">
              <Link href="/dashboard">Tableau de bord</Link>
              <Link href="/applications">Demandes</Link>
              <Link href="/rules">Règles</Link>
              <Link href="/new">Nouvelle demande</Link>
            </nav>
          )}
        </footer>
      </body>
    </html>
  );
}
