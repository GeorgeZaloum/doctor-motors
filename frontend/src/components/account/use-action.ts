"use client";

import { useRouter } from "next/navigation";
import { useCallback, useState, useTransition } from "react";

import { useErrorText } from "@/lib/api/error-text";

/**
 * Runs one mutation for a signed-in page: busy flag, translated error, and a server refresh afterwards so
 * the lists (rendered on the server) show the new state.
 */
export function useAction() {
  const router = useRouter();
  const errorText = useErrorText();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, startRefresh] = useTransition();

  const run = useCallback(
    async <T,>(work: () => Promise<T>, { refresh = true }: { refresh?: boolean } = {}): Promise<T | undefined> => {
      setBusy(true);
      setError(null);
      try {
        const result = await work();
        if (refresh) startRefresh(() => router.refresh());
        return result;
      } catch (failure) {
        setError(errorText(failure));
        return undefined;
      } finally {
        setBusy(false);
      }
    },
    [errorText, router],
  );

  return { run, busy: busy || refreshing, error, clearError: () => setError(null) };
}
