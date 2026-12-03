"use client";

import { hardNavigate } from "@/lib/hard-navigate";

import { createApiClient } from "./client";

/**
 * The browser's API client. It calls the schema paths (/api/v1/...) on its own origin, where the
 * BFF route handler adds the session token. When the session is over (401), the user goes back to
 * the sign-in page and returns here afterwards.
 */
export const api = createApiClient({ baseUrl: "" });

api.use({
  onResponse({ response }) {
    if (response.status === 401 && typeof window !== "undefined") {
      const [, locale] = window.location.pathname.split("/");
      const next = window.location.pathname.slice(locale.length + 1) + window.location.search;
      hardNavigate(`/${locale}/login?next=${encodeURIComponent(next)}&expired=1`);
    }
    return response;
  },
});
