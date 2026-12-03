import type { NextRequest } from "next/server";

import { backendPost, type BackendSession } from "@/lib/auth/backend";
import { errorResponse, forbiddenOrigin, isSameOrigin, readJson } from "@/lib/auth/bff";
import { sessionResponse } from "@/lib/auth/sign-in";

/** Second sign-in step: the challenge from /api/auth/login plus the authenticator (or recovery) code. */
export async function POST(request: NextRequest) {
  if (!isSameOrigin(request)) return forbiddenOrigin();
  const body = await readJson(request);
  if (!body) return errorResponse(400, { code: "invalid_body", message: "Expected a JSON body." });
  return sessionResponse(
    await backendPost<BackendSession>("/api/v1/auth/login/mfa/", { challenge: body.challenge, code: body.code }),
  );
}
