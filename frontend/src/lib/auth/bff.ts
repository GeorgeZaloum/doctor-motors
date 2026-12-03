/**
 * Helpers shared by the BFF route handlers (src/app/api/**).
 * Responses keep the backend envelope, so browser code unwraps them with the same `unwrap()`.
 */
import { type NextRequest, NextResponse } from "next/server";

import type { BackendError } from "./backend";

/**
 * CSRF defence in depth on top of SameSite=Lax: a state-changing request must come from this
 * origin. Browsers always send `Origin` on cross-site POST/PUT/PATCH/DELETE.
 */
export function isSameOrigin(request: NextRequest): boolean {
  const site = request.headers.get("sec-fetch-site");
  if (site && site !== "same-origin" && site !== "none") return false;
  const origin = request.headers.get("origin");
  if (!origin) return true;
  try {
    return new URL(origin).host === request.nextUrl.host;
  } catch {
    return false;
  }
}

export function errorResponse(status: number, error: BackendError) {
  return NextResponse.json({ success: false, error: { details: null, ...error } }, { status });
}

export const forbiddenOrigin = () =>
  errorResponse(403, { code: "csrf_failed", message: "Cross-site request blocked." });

export const notSignedIn = () =>
  errorResponse(401, { code: "not_authenticated", message: "Your session has ended. Please sign in again." });

export async function readJson(request: NextRequest): Promise<Record<string, unknown> | null> {
  const body = (await request.json().catch(() => null)) as unknown;
  return body && typeof body === "object" && !Array.isArray(body) ? (body as Record<string, unknown>) : null;
}
