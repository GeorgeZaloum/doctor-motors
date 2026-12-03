import type { NextRequest } from "next/server";

import { backendPost, type BackendSession } from "@/lib/auth/backend";
import { errorResponse, forbiddenOrigin, isSameOrigin, notSignedIn, readJson } from "@/lib/auth/bff";
import { freshAccessFor } from "@/lib/auth/route-session";
import { sessionResponse } from "@/lib/auth/sign-in";

/**
 * Change the password while signed in. The backend ends every other session and answers with a fresh one
 * for this device, which replaces the cookies here.
 */
export async function POST(request: NextRequest) {
  if (!isSameOrigin(request)) return forbiddenOrigin();
  const body = await readJson(request);
  if (!body) return errorResponse(400, { code: "invalid_body", message: "Expected a JSON body." });
  const session = await freshAccessFor(request);
  if (!session) return notSignedIn();
  return sessionResponse(
    await backendPost<BackendSession>(
      "/api/v1/auth/password/change/",
      { current_password: body.current_password, new_password: body.new_password },
      session.access,
    ),
  );
}
