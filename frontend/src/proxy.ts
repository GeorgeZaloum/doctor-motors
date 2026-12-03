import { type NextRequest, NextResponse } from "next/server";
import { hasLocale } from "next-intl";
import createMiddleware from "next-intl/middleware";

import { routing } from "./i18n/routing";
import { refreshAccessToken } from "./lib/auth/backend";
import { afterSignIn, AUTH_PAGES, type Claims, decodeClaims, isExpiring } from "./lib/auth/claims";
import { ACCESS_COOKIE, clearSession, REFRESH_COOKIE, writeSession } from "./lib/auth/cookies";

const intl = createMiddleware(routing);

/** Pages that need a session. */
const PROTECTED = new Set<string>(["account", "staff"]);
/** Pages a signed-in person has no reason to see; they go straight on. */
const GUEST_ONLY = new Set<string>(AUTH_PAGES);

interface Resolved {
  claims: Claims;
  /** Set when the proxy refreshed the access token during this request. */
  freshAccess?: string;
}

/** Reads the session cookies, refreshing the access token when it is missing or about to expire. */
async function resolveSession(request: NextRequest): Promise<Resolved | null> {
  const access = decodeClaims(request.cookies.get(ACCESS_COOKIE)?.value);
  if (access && !isExpiring(access)) return { claims: access };

  const refreshToken = request.cookies.get(REFRESH_COOKIE)?.value;
  const refresh = decodeClaims(refreshToken);
  if (!refreshToken || !refresh || isExpiring(refresh, 0)) return null;

  const fresh = await refreshAccessToken(refreshToken);
  const claims = decodeClaims(fresh);
  return fresh && claims ? { claims, freshAccess: fresh } : null;
}

/**
 * Next.js 16 proxy (formerly middleware): locale routing (next-intl) + optimistic auth for the account
 * pages. Real authorization stays in the backend; public pages are never touched, so they stay static.
 */
export default async function proxy(request: NextRequest) {
  const [, first, section = ""] = request.nextUrl.pathname.split("/");
  if (!hasLocale(routing.locales, first) || (!PROTECTED.has(section) && !GUEST_ONLY.has(section))) {
    return intl(request);
  }
  const locale = first;
  const session = await resolveSession(request);

  if (GUEST_ONLY.has(section)) {
    if (!session) return intl(request);
    const { searchParams } = request.nextUrl;
    const target = afterSignIn(searchParams.get("next"), searchParams.get("intent"));
    const response = NextResponse.redirect(new URL(`/${locale}${target}`, request.url));
    if (session.freshAccess) writeSession(response.cookies, { access: session.freshAccess });
    return response;
  }

  if (!session) {
    const login = new URL(`/${locale}/login`, request.url);
    login.searchParams.set("next", request.nextUrl.pathname.slice(locale.length + 1) + request.nextUrl.search);
    const response = NextResponse.redirect(login);
    if (request.cookies.has(REFRESH_COOKIE)) clearSession(response.cookies);
    return response;
  }

  if (session.freshAccess) {
    // Server components in this same request must see the new token, and the browser keeps it.
    writeSession(request.cookies, { access: session.freshAccess });
    const response = intl(request);
    writeSession(response.cookies, { access: session.freshAccess });
    return response;
  }
  return intl(request);
}

export const config = {
  matcher: ["/((?!api|_next|_vercel|.*\\..*).*)"],
};
