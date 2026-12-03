import { ArrowLeft, CalendarRange, Gauge, MapPin } from "lucide-react";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";

import { BookForm } from "@/components/rent/book-form";
import { clientMessages } from "@/i18n/client-messages";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { first, type Search } from "@/lib/auth/search";
import { getSession } from "@/lib/auth/session";
import { CURRENCY } from "@/lib/business";
import { drivingLines } from "@/lib/driving-terms";
import { getBranches, getExtras, getFleet } from "@/lib/public-api";
import { parseRentQuery, rentalDays, rentSearch } from "@/lib/rent-query";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Rent.book" });
  return { title: t("title"), robots: { index: false } };
}

/** Booking one rental car for the searched dates. Needs a session: signed-out visitors sign in and come back. */
export default async function RentBookPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Rent.book" });
  const raw = await searchParams;
  const vehicleId = Number(first(raw.vehicle, 9)) || 0;

  const branches = (await getBranches()) ?? [];
  const query = parseRentQuery(raw, branches.filter((b) => b.offers_rentals !== false).map((b) => b.id));
  if (!query || !vehicleId) redirect(`/${locale}/rent`);
  const here = `/rent/book?${rentSearch(query)}&vehicle=${vehicleId}`;
  if (!(await getSession())) redirect(`/${locale}/login?next=${encodeURIComponent(here)}`);

  const [fleet, extras] = await Promise.all([getFleet(query.branch), getExtras()]);
  const car = fleet?.find((row) => row.vehicle_id === vehicleId);
  if (!car) redirect(`/${locale}/rent?${new URLSearchParams({ from: query.from, to: query.to })}`);

  const f = await serverFormat(locale);
  const td = (await getTranslations({ locale, namespace: "Rent.drive" })) as unknown as (key: string, values?: Record<string, string | number>) => string;
  const drive = drivingLines(car.driving, td, f.money, rentalDays(query.from, query.to));
  const name = (id: number) => {
    const b = branches.find((row) => row.id === id);
    return b ? (ar ? b.name_ar : b.name_en) : "";
  };

  return (
    <main id="main" className="min-h-dvh bg-background pb-24 pt-28">
      <NextIntlClientProvider messages={await clientMessages("Rent", "Errors")}>
        <div className="mx-auto grid max-w-6xl gap-8 px-5 sm:px-8">
          <Link href={`/rent?${new URLSearchParams({ from: query.from, to: query.to })}`} className="inline-flex min-h-11 w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
            <ArrowLeft aria-hidden className="size-4 rtl:-scale-x-100" />
            {t("back")}
          </Link>
          <header className="grid gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,22rem)] md:items-center">
            <div className="grid gap-4">
            <p className="text-sm font-semibold tracking-[0.2em] text-accent-text uppercase">{t("title")}</p>
            <h1 className="font-display text-4xl font-semibold sm:text-5xl">{ar ? car.title_ar : car.title_en}</h1>
            <dl className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
              <div className="flex items-center gap-2">
                <MapPin aria-hidden className="size-4 text-accent-text" />
                <dt className="sr-only">{t("branches")}</dt>
                <dd>{t("pickupAt", { branch: name(query.branch) })}</dd>
              </div>
              <div className="flex items-center gap-2">
                <CalendarRange aria-hidden className="size-4 text-accent-text" />
                <dt className="sr-only">{t("dates")}</dt>
                <dd>
                  {f.wall(query.from)} – {f.wall(query.to)} · {t("days", { days: rentalDays(query.from, query.to) })}
                </dd>
              </div>
            </dl>
            </div>
            {car.photos?.[0] ? (
              // eslint-disable-next-line @next/next/no-img-element -- backend media
              <img src={car.photos[0]} alt={ar ? car.title_ar : car.title_en} className="aspect-[16/10] w-full rounded-2xl border border-border object-cover shadow-sm" />
            ) : null}
          </header>
          {drive ? (
            <section aria-labelledby="driving" className="grid gap-3 rounded-2xl border border-border bg-surface p-5 shadow-sm sm:p-6">
              <h2 id="driving" className="flex items-center gap-2 font-display text-lg font-semibold">
                <Gauge aria-hidden className="size-5 text-accent-text" />
                {td("title")}
              </h2>
              <ul className="grid gap-2 text-sm sm:grid-cols-2">
                {[drive.km, drive.fuel, drive.refuel, drive.estimate].filter(Boolean).map((line) => (
                  <li key={line} className="flex gap-2">
                    <span aria-hidden className="mt-2 size-1.5 shrink-0 rounded-full bg-accent" />
                    {line}
                  </li>
                ))}
              </ul>
              <p className="text-xs text-muted-foreground">{td("note")}</p>
            </section>
          ) : null}
          <BookForm
            trip={{
              vehicle_id: car.vehicle_id,
              pickup_branch_id: query.branch,
              return_branch_id: query.returnBranch,
              pickup_at: `${query.from}:00`,
              return_at: `${query.to}:00`,
            }}
            extras={(extras ?? []).map((e) => ({ code: e.code, name: ar ? e.name_ar : e.name_en, kind: e.kind, price: e.price, insurance: Boolean(e.is_insurance) }))}
            returnBranches={branches
              .filter((b) => b.offers_rentals !== false && b.is_active !== false)
              .map((b) => ({ id: b.id, name: `${ar ? b.city_ar : b.city_en} · ${ar ? b.name_ar : b.name_en}` }))}
            currency={CURRENCY}
          />
        </div>
      </NextIntlClientProvider>
    </main>
  );
}
