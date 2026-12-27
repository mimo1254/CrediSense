import type { Metadata } from "next";
import Link from "next/link";
import { cookies } from "next/headers";
import { logout } from "./actions";
import { COOKIE } from "@/lib/api";
import "./globals.css";

export const metadata: Metadata = { title: "CrediSense" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const signedIn = (await cookies()).has(COOKIE);
  return (
    <html lang="fr">
      <body>
        <header>
          <Link href="/" className="brand">CrediSense</Link>
          {signedIn && (
            <nav>
              <Link href="/">Demandes</Link>
              <Link href="/new">Nouvelle demande</Link>
              <form action={logout}><button className="link">Se déconnecter</button></form>
            </nav>
          )}
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}
