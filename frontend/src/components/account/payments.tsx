"use client";

import { CreditCard } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";

import { FormAlert } from "@/components/auth/parts";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/browser";
import { unwrap } from "@/lib/api/envelope";
import { useErrorText } from "@/lib/api/error-text";
import { hardNavigate } from "@/lib/hard-navigate";
import { cn } from "@/lib/utils";

/**
 * Pays an invoice on the provider's hosted page (Stripe Checkout). The backend creates the session and
 * gives back its URL; the provider sends the person back to `returnTo` with `?checkout=…&payment=…`,
 * where <CheckoutReturn> asks the backend for the outcome. Card data never touches this site.
 */
export function PayButton({
  invoiceId,
  returnTo,
  label,
  className,
  size = "md",
}: {
  invoiceId: number;
  /** Locale-less path of the page to come back to, e.g. "/account/bookings". */
  returnTo: string;
  label: string;
  className?: string;
  size?: "sm" | "md" | "lg";
}) {
  const t = useTranslations("Pay");
  const locale = useLocale();
  const errorText = useErrorText();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pay = async () => {
    setBusy(true);
    setError(null);
    try {
      const payment = unwrap(
        await api.POST("/api/v1/billing/me/invoices/{invoice_id}/checkout/", {
          params: { path: { invoice_id: invoiceId } },
          body: { return_path: `/${locale}${returnTo}` },
        }),
      );
      if (!payment.checkout_url) throw new Error("no checkout url");
      hardNavigate(payment.checkout_url); // stays busy until the provider's page loads
    } catch (failure) {
      setError(errorText(failure));
      setBusy(false);
    }
  };

  return (
    <div className={cn("grid gap-2", className)}>
      <Button variant="accent" size={size} loading={busy} onClick={() => void pay()} >
        {busy ? null : <CreditCard aria-hidden />}
        {busy ? t("opening") : label}
      </Button>
      {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null}
    </div>
  );
}

type Outcome = "checking" | "paid" | "pending" | "failed" | "cancelled";

/** Shown on the page the payment provider returns to: confirms the payment once, then cleans the URL. */
export function CheckoutReturn({ checkout, paymentId }: { checkout: string | null; paymentId: number | null }) {
  const t = useTranslations("Pay");
  const router = useRouter();
  const pathname = usePathname();
  const [outcome, setOutcome] = useState<Outcome | null>(paymentId ? "checking" : null);
  const started = useRef(false);

  useEffect(() => {
    if (!paymentId || started.current) return;
    started.current = true;
    const path = { params: { path: { payment_id: paymentId } } };
    void (async () => {
      try {
        // Leaving the provider's page without paying closes the session on our side too.
        const payment = unwrap(
          checkout === "cancelled"
            ? await api.POST("/api/v1/billing/me/payments/{payment_id}/cancel/", path)
            : await api.POST("/api/v1/billing/me/payments/{payment_id}/confirm/", path),
        );
        setOutcome(
          payment.status === "succeeded" ? "paid" : payment.status === "pending" ? "pending" : checkout === "cancelled" ? "cancelled" : "failed",
        );
      } catch {
        setOutcome("failed");
      }
      router.replace(pathname, { scroll: false });
      router.refresh();
    })();
  }, [checkout, paymentId, pathname, router]);

  if (!outcome) return null;
  return (
    <FormAlert tone={outcome === "paid" ? "success" : outcome === "failed" ? "error" : "info"}>{t(`outcome.${outcome}`)}</FormAlert>
  );
}
