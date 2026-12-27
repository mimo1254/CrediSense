import { login } from "../actions";
import { SubmitButton } from "../submit-button";
import { errorMessage } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function Login({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const message = errorMessage((await searchParams).error);
  const supabase = Boolean(process.env.SUPABASE_URL && process.env.SUPABASE_ANON_KEY);
  return (
    <div className="auth">
      <section>
        <h2>Décider vite, sans boîte noire.</h2>
        <ul>
          <li>Score de risque avec seuils visibles</li>
          <li>Preuve de chaque règle déclenchée</li>
          <li>Fiche de paie confrontée au revenu déclaré</li>
        </ul>
      </section>
      <div className="stack">
      <h1>Connexion analyste</h1>
      {message && <p className="notice" role="alert">{message}</p>}
      <form action={login} className="card grid">
        {supabase ? (
          <>
            <label className="full">E-mail<input name="email" type="email" required autoComplete="username" /></label>
            <label className="full">Mot de passe<input name="password" type="password" required autoComplete="current-password" /></label>
          </>
        ) : (
          <label className="full">
            Token de démonstration
            <textarea name="token" rows={4} required autoComplete="off" />
            <span className="muted">Généré par <code>python -m scripts.dev_token</code></span>
          </label>
        )}
        <SubmitButton label="Se connecter" pending="Connexion…" />
      </form>
      </div>
    </div>
  );
}
