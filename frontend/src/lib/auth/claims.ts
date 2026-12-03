/**
 * JWT claims. Runtime-neutral (proxy, server, browser).
 *
 * Tokens are only *decoded* here, never verified: the backend verifies every request. The proxy uses the
 * claims for optimistic routing (is there a session, is the access token about to expire).
 * Role names mirror backend/shared/roles.py.
 */

export const STAFF_ROLES = [
  "system_admin",
  "sales_manager",
  "rental_manager",
  "accountant",
  "sales_agent",
  "rental_agent",
  "inspector",
] as const;
export type Role = (typeof STAFF_ROLES)[number] | "customer";

export interface Claims {
  userId: number;
  role: Role;
  branchId: number | null;
  /** Expiry, seconds since the epoch. */
  exp: number;
}

function base64UrlDecode(segment: string): string {
  const base64 = segment.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(segment.length / 4) * 4, "=");
  const binary = atob(base64);
  const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

const isStaffRole = (value: unknown): value is (typeof STAFF_ROLES)[number] =>
  typeof value === "string" && (STAFF_ROLES as readonly string[]).includes(value);

export function decodeClaims(token: string | undefined | null): Claims | null {
  if (!token) return null;
  const [, payload] = token.split(".");
  if (!payload) return null;
  try {
    const raw = JSON.parse(base64UrlDecode(payload)) as Record<string, unknown>;
    if (typeof raw.user_id !== "number" && typeof raw.user_id !== "string") return null;
    if (typeof raw.exp !== "number") return null;
    return {
      userId: Number(raw.user_id),
      role: isStaffRole(raw.role) ? raw.role : "customer",
      branchId: typeof raw.branch_id === "number" ? raw.branch_id : null,
      exp: raw.exp,
    };
  } catch {
    return null;
  }
}

export const isStaff = (claims: Pick<Claims, "role">) => claims.role !== "customer";

/** True when the token expires within `skewSeconds` (default: one minute of clock and network slack). */
export function isExpiring(claims: Claims, skewSeconds = 60): boolean {
  return claims.exp * 1000 - Date.now() <= skewSeconds * 1000;
}

/** Locale-less home of a signed-in person. Staff tools are a later phase; for now everyone lands here. */
export const ACCOUNT_HOME = "/account";

/**
 * Only same-site, locale-less paths are accepted as a post-login target (no open redirects).
 * Returns null for anything else, including the auth pages themselves.
 */
export function safeNextPath(value: string | null | undefined): string | null {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) return null;
  if (/[\u0000-\u001f]/.test(value)) return null;
  if (AUTH_PAGES.some((page) => value === `/${page}` || value.startsWith(`/${page}?`) || value.startsWith(`/${page}/`))) {
    return null;
  }
  return value;
}

/** What the visitor wanted to do on the car page before being asked to sign in (F2b CTAs). */
export const INTENTS = ["reserve", "test_drive"] as const;
export type Intent = (typeof INTENTS)[number];

export const asIntent = (value: string | null | undefined): Intent | null =>
  (INTENTS as readonly string[]).includes(value ?? "") ? (value as Intent) : null;

/** Where to go after signing in: the requested page (with its intent) or the account. */
export function afterSignIn(next: string | null | undefined, intent: string | null | undefined): string {
  const target = safeNextPath(next);
  if (!target) return ACCOUNT_HOME;
  const wanted = asIntent(intent);
  if (!wanted) return target;
  return `${target}${target.includes("?") ? "&" : "?"}intent=${wanted}`;
}

/** Pages for people who are not signed in (a signed-in visitor is sent on). */
export const AUTH_PAGES = ["login", "register", "forgot-password"] as const;
