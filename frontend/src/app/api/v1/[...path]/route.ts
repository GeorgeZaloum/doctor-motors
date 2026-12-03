import { type NextRequest, NextResponse } from "next/server";

import { BACKEND_URL } from "@/lib/api/client";
import { errorResponse, forbiddenOrigin, isSameOrigin, notSignedIn } from "@/lib/auth/bff";
import { clearSession, writeSession } from "@/lib/auth/cookies";
import { freshAccessFor } from "@/lib/auth/route-session";

/**
 * BFF pass-through for every backend endpoint under /api/v1. The browser calls the same paths as
 * the OpenAPI schema on its own origin (so no CORS); this handler adds the bearer token from the
 * httpOnly cookie. Bodies are streamed both ways, so attachment uploads (multipart) and downloads
 * work unchanged. Auth endpoints have their own handlers under /api/auth.
 */

/** Request headers worth forwarding. Cookies never reach the backend. */
const FORWARD_REQUEST = ["accept", "accept-language", "content-type", "content-length", "if-none-match"];
/** Response headers worth returning (downloads need the disposition). */
const FORWARD_RESPONSE = ["content-type", "content-disposition", "content-length", "etag", "cache-control", "retry-after"];

type Context = { params: Promise<{ path: string[] }> };

async function forward(request: NextRequest, { params }: Context) {
  const unsafe = !["GET", "HEAD", "OPTIONS"].includes(request.method);
  if (unsafe && !isSameOrigin(request)) return forbiddenOrigin();

  const { path } = await params;
  // A segment is a single path step: an encoded "/" or "\" (auth%2Fswitch-company), a leftover "%", or a
  // dot segment would reach a different backend route than the one this check sees once decoded again.
  const unsafeSegment = path.some((segment) => /[/\\%]/.test(segment) || segment === "." || segment === "..");
  if (unsafeSegment || path[0]?.toLowerCase() === "auth") {
    return errorResponse(404, { code: "not_found", message: "Use /api/auth/* for authentication." });
  }

  let session = await freshAccessFor(request);
  if (!session) return notSignedIn();

  // Buffer the body once so a retry after a token refresh can resend it.
  const body = unsafe ? await request.arrayBuffer() : undefined;
  const target = `${BACKEND_URL}/api/v1/${path.map(encodeURIComponent).join("/")}/${request.nextUrl.search}`;

  const send = (access: string) => {
    const headers = new Headers({ Authorization: `Bearer ${access}` });
    for (const name of FORWARD_REQUEST) {
      const value = request.headers.get(name);
      if (value) headers.set(name, value);
    }
    return fetch(target, { method: request.method, headers, body, cache: "no-store", redirect: "manual" });
  };

  let upstream: Response;
  try {
    upstream = await send(session.access);
    if (upstream.status === 401 && !session.refreshed) {
      // The token may have been revoked or expired in flight: one forced refresh, then give up.
      const retry = await freshAccessFor(request, { force: true });
      if (retry) {
        session = retry;
        upstream = await send(session.access);
      }
    }
  } catch {
    return errorResponse(503, { code: "network_error", message: "The server is unreachable. Please try again." });
  }

  const headers = new Headers();
  for (const name of FORWARD_RESPONSE) {
    const value = upstream.headers.get(name);
    if (value) headers.set(name, value);
  }
  const response = new NextResponse(upstream.body, { status: upstream.status, headers });
  if (upstream.status === 401) clearSession(response.cookies);
  else if (session.refreshed) writeSession(response.cookies, { access: session.access });
  return response;
}

export { forward as DELETE, forward as GET, forward as PATCH, forward as POST, forward as PUT };
