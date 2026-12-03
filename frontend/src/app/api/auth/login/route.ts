import { type NextRequest, NextResponse } from "next/server";

import { backendPost, type BackendMfaChallenge, type BackendSession } from "@/lib/auth/backend";
import { errorResponse, forbiddenOrigin, isSameOrigin, readJson } from "@/lib/auth/bff";
import { sessionResponse } from "@/lib/auth/sign-in";

/**
 * Sign in: the tokens go into httpOnly cookies. Accounts with two-step sign-in (staff) get a short-lived
 * challenge back instead, which the browser sends with the code to /api/auth/login/mfa.
 */
export async function POST(request: NextRequest) {
  if (!isSameOrigin(request)) return forbiddenOrigin();
  const body = await readJson(request);
  if (!body) return errorResponse(400, { code: "invalid_body", message: "Expected a JSON body." });

  const result = await backendPost<BackendSession | BackendMfaChallenge>("/api/v1/auth/login/", {
    email: body.email,
    password: body.password,
  });
  if (result.ok && "mfa_required" in result.data) {
    return NextResponse.json({ success: true, data: { mfa_required: true, challenge: result.data.challenge } }, { status: 202 });
  }
  return sessionResponse(result as typeof result & { data: BackendSession });
}
