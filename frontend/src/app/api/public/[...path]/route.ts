import { type NextRequest, NextResponse } from "next/server";

import { BACKEND_URL } from "@/lib/api/client";
import { backendPost } from "@/lib/auth/backend";
import { errorResponse, forbiddenOrigin, isSameOrigin, readJson } from "@/lib/auth/bff";

/**
 * The few backend endpoints a signed-out visitor's browser needs (the /api/v1 pass-through requires a
 * session). A fixed list: the models of a make, the instant car estimate, the website contact form.
 * Writes go through backendPost, which adds the BFF secret so the backend can throttle per visitor.
 */
type Context = { params: Promise<{ path: string[] }> };

export async function GET(_request: NextRequest, { params }: Context) {
  const { path } = await params;
  if (path.length === 3 && path[0] === "models" && /^\d{1,6}$/.test(path[1]) && path[2] === "list") {
    try {
      const response = await fetch(`${BACKEND_URL}/api/v1/catalog/makes/${path[1]}/models/`, { next: { revalidate: 3600 } });
      return new NextResponse(response.body, { status: response.status, headers: { "content-type": "application/json" } });
    } catch {
      return errorResponse(503, { code: "network_error", message: "Backend unreachable." });
    }
  }
  return errorResponse(404, { code: "not_found", message: "Not found." });
}

const WRITES: Record<string, { path: string; fields: string[] }> = {
  estimate: {
    path: "/api/v1/acquisitions/estimate/",
    fields: ["make_id", "model_id", "year", "mileage_km", "self_condition", "accident_history"],
  },
  contact: {
    path: "/api/v1/sales/leads/public/",
    fields: ["branch_id", "full_name", "phone", "email", "message", "vehicle_id"],
  },
};

export async function POST(request: NextRequest, { params }: Context) {
  const { path } = await params;
  const action = path.length === 1 ? WRITES[path[0]] : undefined;
  if (!action || !Object.hasOwn(WRITES, path[0])) return errorResponse(404, { code: "not_found", message: "Not found." });
  if (!isSameOrigin(request)) return forbiddenOrigin();
  const body = await readJson(request);
  if (!body) return errorResponse(400, { code: "invalid_body", message: "Expected a JSON body." });
  const payload = Object.fromEntries(action.fields.filter((field) => field in body).map((field) => [field, body[field]]));
  const result = await backendPost<unknown>(action.path, payload);
  if (!result.ok) return errorResponse(result.status, result.error);
  return NextResponse.json({ success: true, data: result.data ?? null }, { status: result.status });
}
