"use client";

import { ApiError, isApiError, NETWORK_ERROR_CODE } from "@/lib/api/errors";
import { hardNavigate } from "@/lib/hard-navigate";

/** POST to a BFF auth route and unwrap the envelope (throws ApiError). */
export async function authPost<T>(path: string, body: unknown): Promise<{ status: number; data: T }> {
  let response: Response;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
      credentials: "same-origin",
    });
  } catch (error) {
    throw new ApiError({ status: 0, code: NETWORK_ERROR_CODE, message: error instanceof Error ? error.message : "Network error" });
  }
  const payload = (await response.json().catch(() => null)) as
    | { success?: boolean; data?: T; error?: { code?: string; message?: string; details?: unknown } }
    | null;
  if (!response.ok || payload?.success === false) {
    throw new ApiError({
      status: response.status,
      code: payload?.error?.code ?? `http_${response.status}`,
      message: payload?.error?.message ?? response.statusText,
      details: payload?.error?.details,
    });
  }
  return { status: response.status, data: payload?.data as T };
}

/** Full page load into the new session, so every server component renders again with the new cookies. */
export function enterSession(locale: string, path: string) {
  hardNavigate(`/${locale}${path}`);
}

export async function signOut(locale: string) {
  try {
    await authPost("/api/auth/logout", {});
  } finally {
    hardNavigate(`/${locale}/login?signedout=1`);
  }
}

/**
 * Django's password validators reject a password with `rule_violation` (422) and the reasons as a list in
 * `details` (or, from a serializer, 400 with a `password` field). A dead link is also a 422, without the list.
 */
export function isWeakPassword(error: unknown): boolean {
  if (!isApiError(error)) return false;
  if (Array.isArray(error.details) && error.details.length > 0) return true;
  return error.status === 400 && Boolean(error.fieldErrors().password);
}

export const isDeadLink = (error: unknown) =>
  isApiError(error) && (error.status === 422 || error.code === "rule_violation") && !isWeakPassword(error);

/** Keys under `Auth.errors` for the failures every auth form shares. */
export type CommonErrorKey = "throttled" | "network" | "generic";

export function commonErrorKey(error: unknown): CommonErrorKey {
  if (!isApiError(error)) return "generic";
  if (error.code === "throttled" || error.status === 429) return "throttled";
  if (error.code === NETWORK_ERROR_CODE || error.status === 0 || error.status >= 500) return "network";
  return "generic";
}
