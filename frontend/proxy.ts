// Prolonge la session : le cookie d'accès expire un peu avant le token ; on le
// renouvelle alors avec le refresh token (cookie httpOnly, jamais lisible en JS).
import { NextResponse, type NextRequest } from "next/server";
import { COOKIE, REFRESH_COOKIE, refreshSession, sessionCookies } from "@/lib/session";

export async function proxy(request: NextRequest) {
  const refresh = request.cookies.get(REFRESH_COOKIE)?.value;
  if (!refresh || request.cookies.has(COOKIE)) return NextResponse.next();
  const session = await refreshSession(refresh);
  if (!session) {
    const response = NextResponse.next();
    response.cookies.delete(REFRESH_COOKIE);
    return response;
  }
  const cookies = sessionCookies(session);
  for (const c of cookies) request.cookies.set(c.name, c.value); // vu par la page en cours
  const response = NextResponse.next({ request });
  for (const c of cookies) response.cookies.set(c);
  return response;
}

export const config = { matcher: ["/((?!_next|favicon.ico|verify).*)"] };
