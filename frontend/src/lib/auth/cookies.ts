import type { ResponseCookie } from "next/dist/compiled/@edge-runtime/cookies";

/**
 * Session cookies (BFF pattern). The browser never sees a token: both are httpOnly and only the Next.js
 * server reads them, to call the backend with `Authorization: Bearer`.
 *
 * `dm_signed_in` is the one cookie scripts may read. It holds no secret (just "1"): it lets the static
 * public pages show "My account" instead of "Sign in" without turning them into per-request renders.
 */
export const ACCESS_COOKIE = "dm_access";
export const REFRESH_COOKIE = "dm_refresh";
export const SIGNED_IN_COOKIE = "dm_signed_in";

/** Mirrors SIMPLE_JWT in backend/config/settings.py (access 30 min, refresh 7 days). */
const ACCESS_MAX_AGE = 30 * 60;
const REFRESH_MAX_AGE = 7 * 24 * 60 * 60;

const base: Partial<ResponseCookie> = {
  httpOnly: true,
  sameSite: "lax",
  secure: process.env.NODE_ENV === "production",
  path: "/",
};

const accessCookie = (value: string): ResponseCookie => ({ ...base, name: ACCESS_COOKIE, value, maxAge: ACCESS_MAX_AGE });
const refreshCookie = (value: string): ResponseCookie => ({ ...base, name: REFRESH_COOKIE, value, maxAge: REFRESH_MAX_AGE });
const hintCookie = (): ResponseCookie => ({ ...base, httpOnly: false, name: SIGNED_IN_COOKIE, value: "1", maxAge: REFRESH_MAX_AGE });

/** Expired copies, used to sign out. */
const clearedCookies = (): ResponseCookie[] => [
  { ...base, name: ACCESS_COOKIE, value: "", maxAge: 0 },
  { ...base, name: REFRESH_COOKIE, value: "", maxAge: 0 },
  { ...base, httpOnly: false, name: SIGNED_IN_COOKIE, value: "", maxAge: 0 },
];

/** Anything with a `set(cookie)` method: NextResponse.cookies, NextRequest.cookies, cookies() in a route handler. */
interface CookieWriter {
  set(cookie: ResponseCookie): unknown;
}

export function writeSession(target: CookieWriter, tokens: { access: string; refresh?: string }) {
  target.set(accessCookie(tokens.access));
  if (tokens.refresh) {
    target.set(refreshCookie(tokens.refresh));
    target.set(hintCookie());
  }
}

export function clearSession(target: CookieWriter) {
  for (const cookie of clearedCookies()) target.set(cookie);
}
