"use client";

import { LogIn } from "lucide-react";
import { useLocale } from "next-intl";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { isApiError } from "@/lib/api/errors";

import { authPost, enterSession } from "./auth-client";

export interface DemoAccount {
  email: string;
  label: string;
  hint: string;
  home: string;
}

/**
 * One click per seeded account (development / demo builds only; the server page decides whether it exists).
 * Signs in through the normal BFF route, so the session is exactly what a typed sign-in would give.
 */
export function DemoSignIn({ accounts, password, failed }: { accounts: DemoAccount[]; password: string; failed: string }) {
  const locale = useLocale();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  return (
    <div className="grid gap-3">
      <ul className="grid gap-2 sm:grid-cols-2">
        {accounts.map((account) => (
          <li key={account.email}>
            <Button
              variant="outline"
              className="h-auto w-full justify-start gap-3 px-4 py-3 text-start"
              loading={busy === account.email}
              disabled={busy !== null && busy !== account.email}
              onClick={async () => {
                setBusy(account.email);
                setError(null);
                try {
                  await authPost("/api/auth/login", { email: account.email, password });
                  enterSession(locale, account.home);
                } catch (failure) {
                  setBusy(null);
                  setError(`${failed} (${isApiError(failure) ? failure.code : "error"})`);
                }
              }}
            >
              <LogIn className="size-4 shrink-0 text-accent-text" aria-hidden />
              <span className="grid">
                <span className="font-semibold">{account.label}</span>
                <span className="text-xs text-muted-foreground" dir="ltr">
                  {account.email}
                </span>
                <span className="text-xs text-muted-foreground">{account.hint}</span>
              </span>
            </Button>
          </li>
        ))}
      </ul>
      {error ? (
        <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
