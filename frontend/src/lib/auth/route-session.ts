/** Session lookup for BFF route handlers (the proxy does not run on /api). */
import type { NextRequest } from "next/server";

import { refreshAccessToken } from "./backend";
import { decodeClaims, isExpiring } from "./claims";
import { ACCESS_COOKIE, REFRESH_COOKIE } from "./cookies";

export interface RouteSession {
  access: string;
  /** True when the access token was refreshed here and must be written back to the browser. */
  refreshed: boolean;
}

/** The current access token, refreshed when it is missing or about to expire. Null = signed out. */
export async function freshAccessFor(request: NextRequest, { force = false } = {}): Promise<RouteSession | null> {
  const access = request.cookies.get(ACCESS_COOKIE)?.value;
  const claims = decodeClaims(access);
  if (!force && access && claims && !isExpiring(claims)) return { access, refreshed: false };

  const refresh = request.cookies.get(REFRESH_COOKIE)?.value;
  const refreshClaims = decodeClaims(refresh);
  if (!refresh || !refreshClaims || isExpiring(refreshClaims, 0)) return null;
  const fresh = await refreshAccessToken(refresh);
  return fresh ? { access: fresh, refreshed: true } : null;
}
