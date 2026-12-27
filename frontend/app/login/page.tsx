import { login } from "../actions";
import { errorMessage } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function Login({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const message = errorMessage((await searchParams).error);
  const supabase = Boolean(process.env.SUPABASE_URL && process.env.SUPABASE_ANON_KEY);
  return (
    <>
      <h1>Connexion analyste</h1>
      {message && <p className="notice" role="alert">{message}</p>}
      <form action={login} className="grid">
        {supabase ? (
          <>
            <label>E-mail<input name="email" type="email" required autoComplete="username" /></label>
            <label>Mot de passe<input name="password" type="password" required autoComplete="current-password" /></label>
          </>
        ) : (
          <label className="full">
            <span>Token de démonstration (<code>python -m scripts.dev_token</code>)</span>
            <textarea name="token" rows={4} required autoComplete="off" />
          </label>
        )}
        <button className="full">Se connecter</button>
      </form>
    </>
  );
}
