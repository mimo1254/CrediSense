// Session : cookies httpOnly et appels à Supabase Auth, côté serveur uniquement.
export const COOKIE = "credisense_token";
export const REFRESH_COOKIE = "credisense_refresh";

export type Session = { access_token: string; refresh_token?: string; expires_in?: number };

const options = {
  httpOnly: true,
  sameSite: "lax" as const,
  secure: process.env.NODE_ENV === "production",
  path: "/",
};

export function sessionCookies(session: Session) {
  const lifetime = Math.max((session.expires_in ?? 3600) - 60, 60);
  const access = { ...options, name: COOKIE, value: session.access_token, maxAge: lifetime };
  return session.refresh_token
    ? [access, { ...options, name: REFRESH_COOKIE, value: session.refresh_token, maxAge: 8 * 3600 }]
    : [access];
}

async function grant(type: "password" | "refresh_token", body: object): Promise<Session | null> {
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_ANON_KEY;
  if (!url || !key) return null;
  try {
    const response = await fetch(`${url}/auth/v1/token?grant_type=${type}`, {
      method: "POST",
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
      headers: { apikey: key, "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}

export const passwordSession = (email: unknown, password: unknown) => grant("password", { email, password });
export const refreshSession = (token: string) => grant("refresh_token", { refresh_token: token });

/** Invalide la session chez Supabase ; un échec ne bloque pas la déconnexion. */
export async function revoke(accessToken: string): Promise<void> {
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_ANON_KEY;
  if (!url || !key) return;
  await fetch(`${url}/auth/v1/logout?scope=local`, {
    method: "POST",
    signal: AbortSignal.timeout(3000),
    headers: { apikey: key, Authorization: `Bearer ${accessToken}` },
  }).catch(() => undefined);
}
