import { ArrowUpRight, BadgeCheck, CarFront, CircleAlert, Handshake, KeyRound, Mail, Phone, ShieldUser } from "lucide-react";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { isStaff } from "@/lib/auth/claims";
import { accountList, accountRead, renderedAt } from "@/lib/account/server";
import type { components } from "@/lib/api/schema";
import { getMe, requireSession } from "@/lib/auth/session";
import { cn } from "@/lib/utils";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Account" });
  return { title: t("title"), robots: { index: false } };
}

export default async function AccountPage(props: LocaleParams) {
  const locale = await resolveLocale(props);
  const t = await getTranslations({ locale, namespace: "Account" });
  const session = await requireSession(locale, "/account");
  // Staff work in their own workspace; their profile and inbox stay under /account.
  if (isStaff(session)) redirect(`/${locale}/staff`);
  const me = await getMe(session);

  if (!me) {
    return (
      <div role="alert" className="flex items-start gap-3 rounded-xl border border-border bg-surface p-6">
        <CircleAlert className="mt-0.5 size-5 shrink-0 text-destructive" aria-hidden />
        <p>{t("down")}</p>
      </div>
    );
  }

  const { user } = me;
  const role = t(`roles.${session.role}`);
  const activity = isStaff(session) ? null : await activityOf();
  const quick = [
    { href: "/showroom", icon: CarFront, title: t("quick.buy"), body: t("quick.buyBody") },
    { href: "/rent", icon: KeyRound, title: t("quick.rent"), body: t("quick.rentBody") },
    { href: "/sell", icon: Handshake, title: t("quick.sell"), body: t("quick.sellBody") },
  ];

  return (
    <div className="grid gap-10">
      <header className="grid gap-2">
        <p className="text-sm font-semibold tracking-[0.2em] text-accent-text uppercase">{t("title")}</p>
        <h1 className="font-display text-4xl font-semibold tracking-tight sm:text-5xl">
          {t("greeting", { name: user.full_name.split(" ")[0] || user.full_name })}
        </h1>
        <p className="text-muted-foreground">{t("subtitle")}</p>
      </header>

      <section className="grid gap-6 rounded-2xl border border-border bg-surface p-6 shadow-sm sm:grid-cols-[auto_minmax(0,1fr)] sm:items-center sm:p-8">
        <span
          aria-hidden
          className="grid size-16 place-items-center rounded-full bg-accent text-2xl font-semibold text-on-accent"
        >
          {user.full_name.trim().charAt(0).toUpperCase()}
        </span>
        <div className="grid gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <p className="font-display text-2xl font-semibold">{user.full_name}</p>
            <span className="rounded-full border border-border px-3 py-0.5 text-xs font-medium text-muted-foreground">{role}</span>
          </div>
          <dl className="grid gap-2 text-sm sm:grid-cols-2">
            <div className="flex items-center gap-2">
              <dt className="sr-only">{t("email")}</dt>
              <Mail className="size-4 shrink-0 text-muted-foreground" aria-hidden />
              <dd className="min-w-0 truncate" dir="ltr">
                {user.email}
              </dd>
              <dd
                className={cn(
                  "inline-flex shrink-0 items-center gap-1 text-xs font-medium",
                  user.email_verified ? "text-success" : "text-muted-foreground",
                )}
              >
                {user.email_verified ? <BadgeCheck className="size-3.5" aria-hidden /> : null}
                {user.email_verified ? t("verified") : t("notVerified")}
              </dd>
            </div>
            <div className="flex items-center gap-2">
              <dt className="sr-only">{t("phone")}</dt>
              <Phone className="size-4 shrink-0 text-muted-foreground" aria-hidden />
              <dd dir={user.phone ? "ltr" : undefined} className={user.phone ? undefined : "text-muted-foreground"}>
                {user.phone || t("noPhone")}
              </dd>
            </div>
          </dl>
        </div>
      </section>

      {isStaff(session) ? (
        <section className="flex items-start gap-3 rounded-xl border border-border bg-surface-2 p-5 text-sm">
          <ShieldUser className="mt-0.5 size-5 shrink-0 text-accent-text" aria-hidden />
          <div className="grid gap-1">
            <h2 className="font-semibold">{t("staffTitle")}</h2>
            <p className="text-muted-foreground">{t("staffBody", { role })}</p>
          </div>
        </section>
      ) : null}

      <section aria-labelledby="quick" className="grid gap-4">
        <h2 id="quick" className="font-display text-2xl font-semibold">
          {t("quick.title")}
        </h2>
        <ul className="grid gap-4 sm:grid-cols-3">
          {quick.map(({ href, icon: Icon, title, body }) => (
            <li key={href}>
              <Link
                href={href}
                className="group grid h-full gap-3 rounded-2xl border border-border bg-surface p-5 transition-[border-color,transform,box-shadow] duration-300 ease-[var(--ease-lux)] hover:-translate-y-0.5 hover:border-accent/40 hover:shadow-md"
              >
                <span className="flex items-center justify-between">
                  <span className="grid size-11 place-items-center rounded-xl bg-accent/12 text-accent-text">
                    <Icon className="size-5" aria-hidden />
                  </span>
                  <ArrowUpRight
                    className="size-5 text-muted-foreground transition-transform group-hover:-translate-y-0.5 group-hover:text-accent-text ltr:group-hover:translate-x-0.5 rtl:-scale-x-100 rtl:group-hover:-translate-x-0.5"
                    aria-hidden
                  />
                </span>
                <span className="font-semibold">{title}</span>
                <span className="text-sm text-muted-foreground">{body}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      {activity ? (
        <section aria-labelledby="activity" className="grid gap-4">
          <h2 id="activity" className="font-display text-2xl font-semibold">
            {t("activity.title")}
          </h2>
          {activity.some((row) => row.count > 0) ? (
            <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {activity
                .filter((row) => row.count > 0)
                .map((row) => (
                  <li key={row.key}>
                    <Link
                      href={row.href}
                      className="flex items-center justify-between gap-4 rounded-2xl border border-border bg-surface p-5 transition-colors hover:border-accent/40"
                    >
                      <span className="grid gap-0.5">
                        <span className="text-sm text-muted-foreground">{t(`activity.${row.key}`)}</span>
                        <span className={cn("font-display text-3xl font-semibold", row.urgent && "text-accent-text")}>{row.count}</span>
                      </span>
                      <ArrowUpRight aria-hidden className="size-5 text-muted-foreground rtl:-scale-x-100" />
                    </Link>
                  </li>
                ))}
            </ul>
          ) : (
            <div className="grid justify-items-center gap-4 rounded-2xl border border-dashed border-border-strong px-6 py-12 text-center">
              <p className="max-w-sm text-muted-foreground">{t("activity.empty")}</p>
              <Link href="/showroom" className={buttonVariants({ variant: "outline", className: undefined })}>
                {t("activity.browse")}
              </Link>
            </div>
          )}
        </section>
      ) : null}
    </div>
  );
}

/**
 * What is open in each section right now (the overview's activity tiles). Bills to pay are counted by the
 * backend; the other lists come newest first, and what is still open is always among the latest page.
 */
async function activityOf() {
  type Schemas = components["schemas"];
  const latest = async <T,>(path: string) => (await accountList<T>(path, 1, 50))?.rows ?? null;
  const [reservations, drives, deals, bookings, requests, open] = await Promise.all([
    latest<Schemas["Reservation"]>("sales/me/reservations/"),
    latest<Schemas["TestDrive"]>("sales/me/test-drives/"),
    latest<Schemas["CustomerDeal"]>("sales/me/deals/"),
    latest<Schemas["Booking"]>("rentals/me/bookings/"),
    accountRead<Schemas["SellRequest"][]>("acquisitions/me/requests/"),
    accountList<Schemas["InvoiceSummary"]>("billing/me/invoices/?open=true", 1, 1),
  ]);
  const now = renderedAt();
  const count = <T,>(rows: T[] | null, keep: (row: T) => boolean) => (rows ?? []).filter(keep).length;
  return [
    { key: "toPay" as const, href: "/account/payments", urgent: true, count: open?.pagination?.count ?? open?.rows.length ?? 0 },
    { key: "reservations" as const, href: "/account/bookings", urgent: false, count: count(reservations, (r) => ["pending_payment", "active"].includes(r.status ?? "")) },
    { key: "drives" as const, href: "/account/bookings", urgent: false, count: count(drives, (d) => ["requested", "confirmed"].includes(d.status ?? "") && new Date(d.ends_at).getTime() > now) },
    { key: "deals" as const, href: "/account/purchases", urgent: false, count: count(deals, (d) => !["delivered", "cancelled"].includes(d.status ?? "")) },
    { key: "rentals" as const, href: "/account/rentals", urgent: false, count: count(bookings, (b) => ["pending_payment", "confirmed", "active"].includes(b.status ?? "")) },
    { key: "sell" as const, href: "/account/sell", urgent: false, count: count(requests, (r) => ["submitted", "appointment", "appraised", "offered", "accepted"].includes(r.status ?? "")) },
  ];
}
