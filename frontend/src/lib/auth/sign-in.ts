/** Shared by the login and MFA BFF routes: backend session → httpOnly cookies → the browser learns only who. */
import { NextResponse } from "next/server";

import type { BackendResult, BackendSession } from "./backend";
import { errorResponse } from "./bff";
import { decodeClaims, isStaff } from "./claims";
import { writeSession } from "./cookies";

export function sessionResponse(result: BackendResult<BackendSession>) {
  if (!result.ok) return errorResponse(result.status, result.error);
  const { access, refresh, user } = result.data;
  const claims = decodeClaims(access);
  if (!claims) return errorResponse(502, { code: "bad_token", message: "The server returned an unreadable session." });

  const response = NextResponse.json({
    success: true,
    data: { user: { full_name: user.full_name, preferred_language: user.preferred_language }, staff: isStaff(claims) },
  });
  writeSession(response.cookies, { access, refresh });
  return response;
}
