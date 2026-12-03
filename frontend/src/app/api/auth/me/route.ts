import { type NextRequest, NextResponse } from "next/server";

import { backendSend, type BackendUser } from "@/lib/auth/backend";
import { errorResponse, forbiddenOrigin, isSameOrigin, notSignedIn, readJson } from "@/lib/auth/bff";
import { writeSession } from "@/lib/auth/cookies";
import { freshAccessFor } from "@/lib/auth/route-session";

/** The person's own name, phone and message language (`PATCH /auth/me/`). Only those three fields pass. */
export async function PATCH(request: NextRequest) {
  if (!isSameOrigin(request)) return forbiddenOrigin();
  const body = await readJson(request);
  if (!body) return errorResponse(400, { code: "invalid_body", message: "Expected a JSON body." });
  const session = await freshAccessFor(request);
  if (!session) return notSignedIn();

  const payload = Object.fromEntries(
    (["full_name", "phone", "preferred_language"] as const).filter((key) => key in body).map((key) => [key, body[key]]),
  );
  const result = await backendSend<BackendUser>("PATCH", "/api/v1/auth/me/", payload, session.access);
  if (!result.ok) return errorResponse(result.status, result.error);
  const response = NextResponse.json({ success: true, data: result.data });
  if (session.refreshed) writeSession(response.cookies, { access: session.access });
  return response;
}
