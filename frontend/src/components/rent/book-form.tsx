"use client";

import { CreditCard, TicketPercent } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useMemo, useState } from "react";

import { FormAlert } from "@/components/auth/parts";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { unwrap } from "@/lib/api/envelope";
import { useErrorText } from "@/lib/api/error-text";
import { isApiError } from "@/lib/api/errors";
import { RENTAL_FREE_CANCEL_HOURS } from "@/lib/business";
import { useFormatters } from "@/lib/format";
import { hardNavigate } from "@/lib/hard-navigate";
import { cn } from "@/lib/utils";

export interface ExtraOption {
  code: string;
  name: string;
  kind: "per_day" | "per_booking";
  price: string;
  insurance: boolean;
}

interface Quote {
  days: number;
  daily_rate: string;
  lines: { kind: string; label_ar: string; label_en: string; quantity: number; unit_price: string; amount: string }[];
  rental_amount: string;
  discount: string;
  coupon_error: string | null;
  total: string;
  deposit: string;
}

/**
 * Choose extras and a coupon, see the backend's exact quote (re-asked on every change), then book: the
 * booking is created and the rental invoice opens on the payment page right away.
 */
export function BookForm({
  trip,
  extras,
  currency,
  returnBranches,
}: {
  trip: { vehicle_id: number; pickup_branch_id: number; return_branch_id: number; pickup_at: string; return_at: string };
  extras: ExtraOption[];
  currency: string;
  /** Where the car may be handed back (pickup branch first). */
  returnBranches: { id: number; name: string }[];
}) {
  const t = useTranslations("Rent.book");
  const locale = useLocale();
  const ar = locale === "ar";
  const { money } = useFormatters();
  const errorText = useErrorText();
  const [chosen, setChosen] = useState<Record<string, number>>({});
  const [couponDraft, setCouponDraft] = useState("");
  const [coupon, setCoupon] = useState("");
  const [quote, setQuote] = useState<Quote | null>(null);
  const [quoteError, setQuoteError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [needsProfile, setNeedsProfile] = useState(false);
  const [elsewhere, setElsewhere] = useState(trip.return_branch_id !== trip.pickup_branch_id);
  const [returnBranch, setReturnBranch] = useState(trip.return_branch_id);
  const others = returnBranches.filter((b) => b.id !== trip.pickup_branch_id);

  const body = useMemo(
    () => ({ ...trip, return_branch_id: elsewhere ? returnBranch : trip.pickup_branch_id, extras: chosen, coupon_code: coupon, loyalty_points: 0 }),
    [trip, elsewhere, returnBranch, chosen, coupon],
  );

  useEffect(() => {
    let alive = true;
    void (async () => {
      try {
        const result = unwrap(await api.POST("/api/v1/rentals/quote/", { body })) as unknown as Quote;
        if (alive) {
          setQuote(result);
          setQuoteError(null);
        }
      } catch (failure) {
        if (alive) setQuoteError(errorText(failure));
      }
    })();
    return () => {
      alive = false;
    };
  }, [body, errorText]);

  const book = async () => {
    setBusy(true);
    setError(null);
    try {
      const booking = unwrap(await api.POST("/api/v1/rentals/me/bookings/", { body }));
      try {
        if (!booking.invoice_id) throw new Error("no invoice");
        const payment = unwrap(
          await api.POST("/api/v1/billing/me/invoices/{invoice_id}/checkout/", {
            params: { path: { invoice_id: booking.invoice_id } },
            body: { return_path: `/${locale}/account/rentals` },
          }),
        );
        hardNavigate(payment.checkout_url ?? `/${locale}/account/rentals`);
      } catch {
        hardNavigate(`/${locale}/account/rentals`);
      }
    } catch (failure) {
      setError(errorText(failure));
      setNeedsProfile(isApiError(failure) && /licen[cs]e/i.test(failure.message));
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-start">
      <section aria-labelledby="extras" className="grid gap-4 rounded-2xl border border-border bg-surface p-5 shadow-sm sm:p-7">
        {others.length ? (
          <div className="grid gap-3 rounded-xl border border-border p-4">
            <label className="flex cursor-pointer items-center gap-3 text-sm font-medium">
              <input
                type="checkbox"
                checked={elsewhere}
                onChange={(event) => {
                  setElsewhere(event.target.checked);
                  if (event.target.checked && returnBranch === trip.pickup_branch_id) setReturnBranch(others[0].id);
                }}
                className="size-5 accent-[var(--color-accent)]"
              />
              {t("returnElsewhere")}
            </label>
            {elsewhere ? (
              <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t("returnBranch")}>
                {others.map((b) => (
                  <button
                    key={b.id}
                    type="button"
                    role="radio"
                    aria-checked={returnBranch === b.id}
                    onClick={() => setReturnBranch(b.id)}
                    className={cn(
                      "h-9 rounded-full border px-4 text-sm transition-colors",
                      returnBranch === b.id ? "border-accent bg-accent text-on-accent" : "border-border hover:border-border-strong",
                    )}
                  >
                    {b.name}
                  </button>
                ))}
                <p className="w-full text-xs text-muted-foreground">{t("oneWayNote")}</p>
              </div>
            ) : null}
          </div>
        ) : null}
        <h2 id="extras" className="font-display text-xl font-semibold">
          {t("extras")}
        </h2>
        <ul className="grid gap-2">
          {extras.map((extra) => {
            const on = Boolean(chosen[extra.code]);
            return (
              <li key={extra.code}>
                <label
                  className={cn(
                    "flex min-h-14 cursor-pointer items-center gap-4 rounded-xl border px-4 transition-colors",
                    on ? "border-accent bg-accent/8" : "border-border hover:border-border-strong",
                  )}
                >
                  <input
                    type="checkbox"
                    checked={on}
                    onChange={() =>
                      setChosen((current) => {
                        const next = { ...current };
                        if (next[extra.code]) delete next[extra.code];
                        else next[extra.code] = 1;
                        return next;
                      })
                    }
                    className="size-5 accent-[var(--color-accent)]"
                  />
                  <span className="grid flex-1">
                    <span className="font-medium">{extra.name}</span>
                    {extra.insurance ? <span className="text-xs text-muted-foreground">{t("insuranceHint")}</span> : null}
                  </span>
                  <span className="text-sm text-muted-foreground" dir="ltr">
                    {money(extra.price, currency)}
                  </span>
                  <span className="text-xs text-muted-foreground">{extra.kind === "per_day" ? t("perDay") : t("perBooking")}</span>
                </label>
              </li>
            );
          })}
        </ul>

        <form
          className="mt-2 flex flex-wrap items-end gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            setCoupon(couponDraft.trim().toUpperCase());
          }}
        >
          <label className="grid flex-1 gap-2 text-sm font-medium" htmlFor="coupon">
            {t("coupon")}
            <Input id="coupon" value={couponDraft} maxLength={32} onChange={(event) => setCouponDraft(event.target.value)} dir="ltr" className="text-start uppercase" />
          </label>
          <Button type="submit" variant="outline" >
            <TicketPercent aria-hidden />
            {t("apply")}
          </Button>
        </form>
        {quote?.coupon_error && coupon ? <p className="text-sm text-destructive">{t("couponBad")}</p> : null}
        {coupon && quote && !quote.coupon_error ? <p className="text-sm text-success">{t("couponOk", { code: coupon })}</p> : null}
      </section>

      <aside className="grid gap-4 rounded-2xl border border-border bg-surface p-5 shadow-sm sm:p-7 lg:sticky lg:top-28" aria-live="polite">
        <h2 className="font-display text-xl font-semibold">{t("summary")}</h2>
        {quoteError ? <FormAlert tone="error">{quoteError}</FormAlert> : null}
        {quote ? (
          <>
            <ul className="grid gap-2 text-sm">
              {quote.lines.map((line, index) => (
                <li key={index} className="flex justify-between gap-3">
                  <span>
                    {ar ? line.label_ar : line.label_en}
                    {line.quantity > 1 ? <span className="text-muted-foreground"> × {line.quantity}</span> : null}
                  </span>
                  <span dir="ltr">{money(line.amount, currency)}</span>
                </li>
              ))}
              {Number(quote.discount) > 0 ? (
                <li className="flex justify-between gap-3 text-success">
                  <span>{t("discount")}</span>
                  <span dir="ltr">−{money(quote.discount, currency)}</span>
                </li>
              ) : null}
            </ul>
            <div className="flex items-end justify-between border-t border-border pt-3">
              <span className="font-semibold">{t("total")}</span>
              <span className="font-display text-2xl font-semibold" dir="ltr">
                {money(quote.total, currency)}
              </span>
            </div>
            <p className="text-xs text-muted-foreground">{t("depositNote", { amount: money(quote.deposit, currency) })}</p>
          </>
        ) : !quoteError ? (
          <p className="text-sm text-muted-foreground">{t("pricing")}</p>
        ) : null}
        {error ? (
          <FormAlert
            tone="error"
            action={
              needsProfile ? (
                <Link href="/account/profile" className="w-fit font-medium text-accent-text hover:underline">
                  {t("toProfile")}
                </Link>
              ) : null
            }
          >
            {error}
          </FormAlert>
        ) : null}
        <Button variant="accent" size="lg" loading={busy} disabled={!quote || Boolean(quoteError)} onClick={() => void book()}>
          {busy ? null : <CreditCard aria-hidden />}
          {busy ? t("working") : t("confirm")}
        </Button>
        <p className="text-xs text-muted-foreground">{t("cancelNote", { hours: RENTAL_FREE_CANCEL_HOURS })}</p>
      </aside>
    </div>
  );
}
