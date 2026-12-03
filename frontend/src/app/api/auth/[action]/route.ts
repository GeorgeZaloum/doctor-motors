import { type NextRequest, NextResponse } from "next/server";

import { backendPost } from "@/lib/auth/backend";
import { errorResponse, forbiddenOrigin, isSameOrigin, readJson } from "@/lib/auth/bff";

/**
 * The public account steps that set no session: sign up, confirm the email, resend the confirmation,
 * ask for a reset link, choose a password from a link. Each action has a fixed backend path and a fixed
 * list of fields, so nothing else the browser sends reaches the backend.
 */
const ACTIONS = {
  signup: { path: "/api/v1/auth/signup/", fields: ["email", "password", "full_name", "phone", "preferred_language"] },
  "verify-email": { path: "/api/v1/auth/verify-email/", fields: ["token"] },
  "resend-verification": { path: "/api/v1/auth/verify-email/resend/", fields: ["email"] },
  "password-reset": { path: "/api/v1/auth/password/reset/", fields: ["email"] },
  "password-set": { path: "/api/v1/auth/password/set/", fields: ["token", "password"] },
} as const;

type Action = keyof typeof ACTIONS;
type Context = { params: Promise<{ action: string }> };

export async function POST(request: NextRequest, { params }: Context) {
  const { action } = await params;
  if (!Object.hasOwn(ACTIONS, action)) return errorResponse(404, { code: "not_found", message: "Unknown action." });
  if (!isSameOrigin(request)) return forbiddenOrigin();
  const body = await readJson(request);
  if (!body) return errorResponse(400, { code: "invalid_body", message: "Expected a JSON body." });

  const { path, fields } = ACTIONS[action as Action];
  const payload = Object.fromEntries(fields.filter((field) => field in body).map((field) => [field, body[field]]));
  const result = await backendPost<unknown>(path, payload);
  if (!result.ok) return errorResponse(result.status, result.error);
  // Only the confirmation steps answer with a user; pass back just what the page shows.
  const data =
    result.data && typeof result.data === "object" && "email" in result.data
      ? { email: (result.data as { email: string }).email }
      : null;
  return NextResponse.json({ success: true, data }, { status: result.status === 202 ? 202 : 200 });
}
