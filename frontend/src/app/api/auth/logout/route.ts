import { type NextRequest, NextResponse } from "next/server";

import { backendPost } from "@/lib/auth/backend";
import { forbiddenOrigin, isSameOrigin } from "@/lib/auth/bff";
import { clearSession } from "@/lib/auth/cookies";
import { freshAccessFor } from "@/lib/auth/route-session";

/**
 * Sign out: the backend ends every session of this person (their tokens, including any copy of the
 * refresh token someone else holds, stop working at once), then both cookies are dropped. If the backend
 * cannot be reached the cookies are dropped anyway - signing out never fails on this device.
 */
export async function POST(request: NextRequest) {
  if (!isSameOrigin(request)) return forbiddenOrigin();
  const session = await freshAccessFor(request);
  if (session) await backendPost("/api/v1/auth/sign-out-everywhere/", {}, session.access);
  const response = NextResponse.json({ success: true, data: null });
  clearSession(response.cookies);
  return response;
}
