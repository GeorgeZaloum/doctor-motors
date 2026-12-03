import createClient from "openapi-fetch";

import { ApiError, NETWORK_ERROR_CODE } from "./errors";
import type { paths } from "./schema";

/**
 * Typed API client generated from the backend OpenAPI schema (`npm run gen:api`).
 * Browser code talks to the Next.js BFF (same origin, cookies carry the session — F2);
 * server code talks to the backend directly.
 */
export function createApiClient({ baseUrl, headers }: { baseUrl: string; headers?: HeadersInit }) {
  const client = createClient<paths>({ baseUrl, headers });
  client.use({
    onError({ error }) {
      return new ApiError({
        status: 0,
        code: NETWORK_ERROR_CODE,
        message: error instanceof Error ? error.message : "Network error",
      });
    },
  });
  return client;
}

export type ApiClient = ReturnType<typeof createApiClient>;

/** Base URL of the Django backend, used only on the server (BFF route handlers, server components). */
export const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8010";
