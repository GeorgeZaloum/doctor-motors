"use client";

import { CalendarCheck, CircleCheck, Heart, KeyRound, ShieldCheck, Timer } from "lucide-react";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { useEffect, useMemo, useState } from "react";

import { FormAlert } from "@/components/auth/parts";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { unwrap } from "@/lib/api/envelope";
import { useErrorText } from "@/lib/api/error-text";
import { useSignedIn } from "@/lib/auth/use-signed-in";
import { addDays, businessNow, isOpenDay, type OpeningHours, slotsFor } from "@/lib/branch-time";
import { CURRENCY, RESERVATION_DEPOSIT, RESERVATION_HOLD_HOURS, RESERVATION_PAY_MINUTES, TEST_DRIVE_MINUTES } from "@/lib/business";
import { hardNavigate } from "@/lib/hard-navigate";
import { formatMoney } from "@/lib/money";
import { cn } from "@/lib/utils";

type Intent = "reserve" | "test_drive";

/**
 * The car page's calls to action. Signed out, they lead to sign-in and back here with the intent; signed
 * in, they open the reservation (deposit → payment page) or the test-drive booking right on the page.
 */
export function CarActions({
  vehicleId,
  reserved,
  hours,
  intent,
}: {
  vehicleId: number;
  reserved: boolean;
  hours: OpeningHours[];
  intent: Intent | null;
}) {
  const t = useTranslations("Car");
  const tCommon = useTranslations("Common");
  const signedIn = useSignedIn();
  const [chosen, setChosen] = useState<Intent | null>(null);
  const [dismissed, setDismissed] = useState(false);
  // Back from sign-in with an intent: that step opens by itself (once).
  const fromIntent = !dismissed && signedIn && intent && !(intent === "reserve" && reserved) ? intent : null;
  const open = chosen ?? fromIntent;
  const setOpen = (value: Intent | null) => {
    setChosen(value);
    if (value === null) setDismissed(true);
  };

  // Drop the intent from the URL so a reload does not reopen the step.
  useEffect(() => {
    if (!intent) return;
    const url = new URL(window.location.href);
    url.searchParams.delete("intent");
    window.history.replaceState(null, "", url);
  }, [intent]);

  const next = encodeURIComponent(`/showroom/${vehicleId}`);
  const reserveClass = buttonVariants({ variant: "accent", size: "lg", className: cn("", reserved && "pointer-events-none opacity-50") });
  const driveClass = buttonVariants({ variant: "outline", size: "lg", className: undefined });

  if (!signedIn) {
    return (
      <>
        <Link href={`/login?next=${next}&intent=reserve`} aria-disabled={reserved} className={reserveClass}>
          <KeyRound aria-hidden />
          {t("reserve")}
        </Link>
        <Link href={`/login?next=${next}&intent=test_drive`} className={driveClass}>
          <CalendarCheck aria-hidden />
          {t("testDrive")}
        </Link>
      </>
    );
  }

  return (
    <>
      <Button variant="accent" size="lg" disabled={reserved} onClick={() => setOpen("reserve")}>
        <KeyRound aria-hidden />
        {t("reserve")}
      </Button>
      <Button variant="outline" size="lg" onClick={() => setOpen("test_drive")}>
        <CalendarCheck aria-hidden />
        {t("testDrive")}
      </Button>
      <WishButton vehicleId={vehicleId} />
      <Dialog open={open !== null} onOpenChange={(value) => !value && setOpen(null)}>
        <DialogContent className="max-w-lg" closeLabel={tCommon("close")}>
          {open === "reserve" ? <ReserveStep vehicleId={vehicleId} /> : null}
          {open === "test_drive" ? <TestDriveStep vehicleId={vehicleId} hours={hours} /> : null}
        </DialogContent>
      </Dialog>
    </>
  );
}

function ReserveStep({ vehicleId }: { vehicleId: number }) {
  const t = useTranslations("Car.reserveFlow");
  const locale = useLocale();
  const errorText = useErrorText();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const deposit = formatMoney(RESERVATION_DEPOSIT, CURRENCY);

  const reserve = async () => {
    setBusy(true);
    setError(null);
    try {
      const reservation = unwrap(await api.POST("/api/v1/sales/me/reservations/", { body: { vehicle_id: vehicleId } }));
      // Straight to the payment page; if it cannot open, the bookings page offers "Pay" again.
      try {
        if (!reservation.invoice_id) throw new Error("no invoice");
        const payment = unwrap(
          await api.POST("/api/v1/billing/me/invoices/{invoice_id}/checkout/", {
            params: { path: { invoice_id: reservation.invoice_id } },
            body: { return_path: `/${locale}/account/bookings` },
          }),
        );
        hardNavigate(payment.checkout_url ?? `/${locale}/account/bookings`);
      } catch {
        hardNavigate(`/${locale}/account/bookings`);
      }
    } catch (failure) {
      setError(errorText(failure));
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-5">
      <DialogHeader>
        <DialogTitle className="font-display text-2xl">{t("title")}</DialogTitle>
        <DialogDescription>{t("subtitle", { deposit })}</DialogDescription>
      </DialogHeader>
      <ul className="grid gap-3 text-sm">
        <Point icon={ShieldCheck}>{t("refundable")}</Point>
        <Point icon={Timer}>{t("payWithin", { minutes: RESERVATION_PAY_MINUTES })}</Point>
        <Point icon={KeyRound}>{t("hold", { hours: RESERVATION_HOLD_HOURS })}</Point>
      </ul>
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      <Button variant="accent" size="lg" loading={busy} onClick={() => void reserve()} >
        {busy ? t("working") : t("confirm", { deposit })}
      </Button>
    </div>
  );
}

function TestDriveStep({ vehicleId, hours }: { vehicleId: number; hours: OpeningHours[] }) {
  const t = useTranslations("Car.driveFlow");
  const errorText = useErrorText();
  const now = useMemo(() => businessNow(), []);
  const days = useMemo(
    () => Array.from({ length: 14 }, (_, index) => addDays(now.date, index)).filter((date) => isOpenDay(date, hours)),
    [now.date, hours],
  );
  const [date, setDate] = useState(days[0] ?? "");
  const [time, setTime] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const format = useFormatter();

  // At least an hour ahead (the backend rule), rounded up to the next slot.
  const slots = slotsFor(date, hours, { length: TEST_DRIVE_MINUTES, notBefore: date === now.date ? now.minutes + 61 : 0 });
  const dayLabel = (value: string) =>
    format.dateTime(new Date(`${value}T12:00:00Z`), { weekday: "short", day: "numeric", month: "short", timeZone: "UTC", numberingSystem: "latn" });

  const book = async () => {
    if (!time) return;
    setBusy(true);
    setError(null);
    try {
      unwrap(await api.POST("/api/v1/sales/me/test-drives/", { body: { vehicle_id: vehicleId, starts_at: `${date}T${time}:00` } }));
      setDone(`${dayLabel(date)} · ${time}`);
    } catch (failure) {
      setError(errorText(failure));
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <div className="grid gap-5" aria-live="polite">
        <span className="grid size-14 place-items-center rounded-2xl bg-success/12 text-success">
          <CircleCheck className="size-7" aria-hidden />
        </span>
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">{t("doneTitle")}</DialogTitle>
          <DialogDescription>{t("doneBody", { when: done })}</DialogDescription>
        </DialogHeader>
        <Link href="/account/bookings" className={buttonVariants({ variant: "accent", size: "lg", className: undefined })}>
          {t("toBookings")}
        </Link>
      </div>
    );
  }

  return (
    <div className="grid gap-5">
      <DialogHeader>
        <DialogTitle className="font-display text-2xl">{t("title")}</DialogTitle>
        <DialogDescription>{t("subtitle", { minutes: TEST_DRIVE_MINUTES })}</DialogDescription>
      </DialogHeader>
      {days.length === 0 ? (
        <FormAlert tone="info">{t("noDays")}</FormAlert>
      ) : (
        <>
          <fieldset className="grid gap-2">
            <legend className="mb-2 text-sm font-medium">{t("day")}</legend>
            <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1 [scrollbar-width:thin]">
              {days.map((value) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={value === date}
                  onClick={() => {
                    setDate(value);
                    setTime(null);
                  }}
                  className="min-h-11 shrink-0 rounded-xl border border-border px-3 text-sm transition-colors hover:border-accent/50 aria-pressed:border-accent aria-pressed:bg-accent aria-pressed:text-on-accent"
                >
                  {dayLabel(value)}
                </button>
              ))}
            </div>
          </fieldset>
          <fieldset className="grid gap-2">
            <legend className="mb-2 text-sm font-medium">{t("time")}</legend>
            {slots.length ? (
              <div className="grid grid-cols-4 gap-2 sm:grid-cols-5" dir="ltr">
                {slots.map((value) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={value === time}
                    onClick={() => setTime(value)}
                    className="min-h-11 rounded-lg border border-border text-sm tabular-nums transition-colors hover:border-accent/50 aria-pressed:border-accent aria-pressed:bg-accent aria-pressed:text-on-accent"
                  >
                    {value}
                  </button>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">{t("noSlots")}</p>
            )}
          </fieldset>
        </>
      )}
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      <Button variant="accent" size="lg" loading={busy} disabled={!time} onClick={() => void book()} >
        {t("confirm")}
      </Button>
    </div>
  );
}

/** Save the car to the wishlist (signed in only). */
function WishButton({ vehicleId }: { vehicleId: number }) {
  const t = useTranslations("Car");
  const [saved, setSaved] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    void api.GET("/api/v1/sales/me/wishlist/").then((result) => {
      if (!alive || !result.response.ok) return;
      const items = unwrap(result) as { vehicle_id: number }[];
      setSaved(items.some((item) => item.vehicle_id === vehicleId));
    });
    return () => {
      alive = false;
    };
  }, [vehicleId]);

  const toggle = async () => {
    setBusy(true);
    try {
      if (saved) unwrap(await api.DELETE("/api/v1/sales/me/wishlist/{vehicle_id}/", { params: { path: { vehicle_id: vehicleId } } }));
      else unwrap(await api.POST("/api/v1/sales/me/wishlist/", { body: { vehicle_id: vehicleId } }));
      setSaved(!saved);
    } finally {
      setBusy(false);
    }
  };

  if (saved === null) return null;
  return (
    <Button variant="ghost" aria-pressed={saved} loading={busy} onClick={() => void toggle().catch(() => {})}>
      {busy ? null : <Heart aria-hidden className={cn(saved && "fill-accent text-accent")} />}
      {saved ? t("saved") : t("save")}
    </Button>
  );
}

function Point({ icon: Icon, children }: { icon: typeof Timer; children: React.ReactNode }) {
  return (
    <li className="flex items-start gap-3">
      <span className="grid size-8 shrink-0 place-items-center rounded-full bg-accent/12 text-accent-text">
        <Icon className="size-4" aria-hidden />
      </span>
      <span className="pt-1.5">{children}</span>
    </li>
  );
}
