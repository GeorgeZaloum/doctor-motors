/**
 * Session access for server components. The proxy has already refreshed an expiring access token before
 * the page renders, so here the cookie is read as-is.
 */
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import { BACKEND_URL } from "@/lib/api/client";

import { type BackendUser, readEnvelope } from "./backend";
import { type Claims, decodeClaims } from "./claims";
import { ACCESS_COOKIE } from "./cookies";

export interface Session extends Claims {
  access: string;
}

export const getSession = cache(async (): Promise<Session | null> => {
  const access = (await cookies()).get(ACCESS_COOKIE)?.value;
  const claims = decodeClaims(access);
  if (!access || !claims) return null;
  return { ...claims, access };
});

/**
 * Guard for signed-in pages. The proxy already redirects, so this is the second line of defence
 * (e.g. a cookie that expired between the proxy and the render).
 */
export async function requireSession(locale: string, here: string): Promise<Session> {
  const session = await getSession();
  if (!session) redirect(`/${locale}/login?next=${encodeURIComponent(here)}`);
  return session;
}

/** GET a backend path as the signed-in person (server side only). */
export async function backendGet<T>(path: string, session: Session) {
  try {
    const response = await fetch(`${BACKEND_URL}${path}`, {
      headers: { Authorization: `Bearer ${session.access}`, Accept: "application/json" },
      cache: "no-store",
    });
    return readEnvelope<T>(response);
  } catch {
    return { ok: false as const, status: 503, error: { code: "network_error", message: "Backend unreachable." } };
  }
}

export interface Me {
  user: BackendUser;
  role: string;
  branch_id: number | null;
}

/** `GET /auth/me/`, once per request. Null when the backend is down or the session was revoked. */
export const getMe = cache(async (session: Session): Promise<Me | null> => {
  const result = await backendGet<Me>("/api/v1/auth/me/", session);
  return result.ok ? result.data : null;
});
