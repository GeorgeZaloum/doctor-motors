/**
 * Server-side calls to the Django auth endpoints (BFF route handlers and the proxy).
 * Never imported by client components: it reads BACKEND_URL and handles raw tokens.
 */
import { headers } from "next/headers";

import { BACKEND_URL } from "@/lib/api/client";
import type { Pagination } from "@/lib/api/envelope";

export interface BackendError {
  code: string;
  message: string;
  details?: unknown;
}

/** `pagination` is set on list answers (backend/shared/pagination.py), null otherwise. */
export type BackendResult<T> =
  | { ok: true; status: number; data: T; pagination?: Pagination | null }
  | { ok: false; status: number; error: BackendError };

/**
 * Who is calling, for the backend's brute-force limits (backend/shared/throttling.py). Every browser
 * reaches Django through this server, so without help Django would see one client. The shared secret
 * (`BFF_SHARED_SECRET`, a development default outside production) tells Django the call comes from here;
 * the client's address is added only from the header a trusted reverse proxy sets and overwrites
 * (`BFF_CLIENT_IP_HEADER`, e.g. x-real-ip) - never from `X-Forwarded-For`, which a client can write.
 */
async function callerHeaders(): Promise<Record<string, string>> {
  const secret =
    process.env.BFF_SHARED_SECRET || (process.env.NODE_ENV === "production" ? "" : "dev-bff-secret");
  if (!secret) return {};
  const ipHeader = process.env.BFF_CLIENT_IP_HEADER;
  let ip: string | null = null;
  if (ipHeader) {
    try {
      ip = (await headers()).get(ipHeader);
    } catch {
      ip = null; // outside a request (build time): no address
    }
  }
  return { "X-BFF-Secret": secret, ...(ip ? { "X-Client-IP": ip.slice(0, 64) } : {}) };
}

/** POST JSON to the backend and unwrap the `{success, data | error}` envelope. */
export function backendPost<T>(path: string, body: unknown, access?: string): Promise<BackendResult<T>> {
  return backendSend<T>("POST", path, body, access);
}

/** Any JSON write to the backend (POST / PATCH), unwrapped like backendPost. */
export async function backendSend<T>(
  method: "POST" | "PATCH",
  path: string,
  body: unknown,
  access?: string,
): Promise<BackendResult<T>> {
  let response: Response;
  try {
    response = await fetch(`${BACKEND_URL}${path}`, {
      method,
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        ...(await callerHeaders()),
        ...(access ? { Authorization: `Bearer ${access}` } : {}),
      },
      body: JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    return { ok: false, status: 503, error: { code: "network_error", message: "Backend unreachable." } };
  }
  return readEnvelope<T>(response);
}

export async function readEnvelope<T>(response: Response): Promise<BackendResult<T>> {
  const payload = (await response.json().catch(() => null)) as
    | { success?: boolean; data?: T; error?: BackendError; pagination?: Pagination }
    | null;
  if (response.ok && payload?.success !== false) {
    return { ok: true, status: response.status, data: (payload?.data ?? payload) as T, pagination: payload?.pagination ?? null };
  }
  return {
    ok: false,
    status: response.status,
    error: payload?.error ?? { code: `http_${response.status}`, message: response.statusText || "Request failed." },
  };
}

/** Exchanges the refresh token for a new access token; null when the session is over. */
export async function refreshAccessToken(refresh: string): Promise<string | null> {
  const result = await backendPost<{ access: string }>("/api/v1/auth/refresh/", { refresh });
  return result.ok ? result.data.access : null;
}

/** UserSerializer in backend/apps/identity/rest/serializers.py. */
export interface BackendUser {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  preferred_language: "ar" | "en";
  email_verified: boolean;
}

/** SessionSerializer (login, MFA step, password change). */
export interface BackendSession {
  access: string;
  refresh: string;
  role: string;
  branch_id: number | null;
  user: BackendUser;
}

/** Login answers 202 with this when the account has two-step sign-in (staff). */
export interface BackendMfaChallenge {
  mfa_required: true;
  challenge: string;
}
