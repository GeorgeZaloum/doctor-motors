import Image from "next/image";
import { CalendarX2, CloudOff, Gauge, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";

import { FleetCard } from "@/components/rent/fleet-card";
import { RentFilters } from "@/components/rent/rent-filters";
import { RentBar } from "@/components/rent/rent-bar";
import { labelTables } from "@/components/showroom/labels";
import { clientMessages } from "@/i18n/client-messages";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { first, type Search } from "@/lib/auth/search";
import { addDays, businessNow, type OpeningHours, slotsFor } from "@/lib/branch-time";
import { drivingLines } from "@/lib/driving-terms";
import { getBranches, getFleet, getOptions } from "@/lib/public-api";
import { dailyFor, matchesKind, parseRentBrowse, type RentBrowse, rentalDays, rentBrowseHref, rentSearch } from "@/lib/rent-query";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Rent" });
  return { title: t("title"), description: t("subtitle") };
}

/** Every weekday and the widest hours any rental branch keeps on it (what the picker may offer). */
function unionHours(branches: { hours?: OpeningHours[] }[]): OpeningHours[] {
  const byDay = new Map<number, OpeningHours>();
  for (const row of branches.flatMap((b) => b.hours ?? [])) {
    const seen = byDay.get(row.weekday);
    byDay.set(
      row.weekday,
      seen ? { weekday: row.weekday, opens: seen.opens < row.opens ? seen.opens : row.opens, closes: seen.closes > row.closes ? seen.closes : row.closes } : row,
    );
  }
  return [...byDay.values()];
}

/** The first stay that can be booked: tomorrow (or the next open day) at 10:00, three days. */
function defaultStay(hours: OpeningHours[]): { from: string; to: string } {
  const today = businessNow().date;
  for (let offset = 1; offset < 14; offset++) {
    const day = addDays(today, offset);
    const slots = slotsFor(day, hours, { length: 30, step: 60 });
    if (!slots.length) continue;
    const time = slots.find((slot) => slot >= "10:00") ?? slots[0];
    for (const length of [3, 2, 4, 1, 5]) {
      if (slotsFor(addDays(day, length), hours, { length: 0, step: 60 }).includes(time)) return { from: `${day}T${time}`, to: `${addDays(day, length)}T${time}` };
    }
  }
  return { from: `${addDays(today, 1)}T10:00`, to: `${addDays(today, 4)}T10:00` };
}

/**
 * Renting, in three moves: pick the stay (day, hour, length - no typing), narrow with a tap (city, kind of
 * car, automatic), book a car. Every car shows its photo, the day price and the price of the whole stay;
 * cars already booked for that stay are left out (with a link to see them anyway).
 */
export default async function RentPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Rent" });
  const td = (await getTranslations({ locale, namespace: "Rent.drive" })) as unknown as (key: string, values?: Record<string, string | number>) => string;
  const raw = await searchParams;

  const [branches, options] = await Promise.all([getBranches(), getOptions()]);
  const rentalBranches = (branches ?? []).filter((b) => b.offers_rentals !== false && b.is_active !== false);
  const hours = unionHours(rentalBranches as { hours?: OpeningHours[] }[]);
  const fallback = defaultStay(hours);
  const parsed = parseRentBrowse(raw, rentalBranches.map((b) => b.id));
  const browse: RentBrowse = parsed ?? { ...fallback, branch: null, kind: null, auto: false, sort: "price", all: false };
  const fleet = await getFleet(browse.branch ?? undefined, { from: browse.from, to: browse.to });
  const labels = labelTables(options);
  const label = (group: string, value: string) => labels[group]?.[value]?.[ar ? "ar" : "en"] ?? value;
  const branchById = new Map(rentalBranches.map((b) => [b.id, b]));
  const f = await serverFormat(locale);
  const days = rentalDays(browse.from, browse.to);

  const matching = (fleet ?? [])
    .filter((car) => !browse.kind || matchesKind(browse.kind, car))
    .filter((car) => !browse.auto || car.transmission !== "manual")
    .sort((a, b) => (dailyFor(days, a) - dailyFor(days, b)) * (browse.sort === "price" ? 1 : -1));
  const free = matching.filter((car) => car.available !== false);
  const shown = browse.all ? [...free, ...matching.filter((car) => car.available === false)] : free;
  const hidden = matching.length - free.length;

  return (
    <main id="main" className="min-h-dvh bg-background pb-24">
      <NextIntlClientProvider messages={await clientMessages("Rent")}>
        <section className="relative overflow-hidden bg-dm-graphite-950 pb-10 pt-28 text-white sm:pt-32">
          {/* An <Image> (not a CSS background) so the browser finds it in the HTML and gets a resized copy first. */}
          <Image src="/scenes/night-road.jpg" alt="" aria-hidden fill priority sizes="100vw" className="object-cover opacity-40" />
          <div aria-hidden className="absolute inset-0 bg-linear-to-b from-dm-graphite-950/30 via-dm-graphite-950/60 to-dm-graphite-950" />
          <div className="relative mx-auto grid max-w-7xl gap-6 px-5 sm:px-8">
            <div className="grid max-w-2xl gap-2">
              <p className="text-sm font-semibold tracking-[0.2em] text-dm-rosso-300 uppercase">{t("eyebrow")}</p>
              <h1 className="font-display text-4xl font-semibold leading-tight sm:text-5xl">{t("title")}</h1>
              <p className="text-white/75 sm:text-lg">{t("subtitleSimple")}</p>
            </div>
            <RentBar
              key={`${browse.from}-${browse.to}-${browse.branch}`}
              browse={browse}
              allHours={hours}
              branches={rentalBranches.map((b) => ({
                id: b.id,
                label: `${ar ? b.city_ar : b.city_en} · ${ar ? b.name_ar : b.name_en}`,
                hours: ((b as { hours?: OpeningHours[] }).hours ?? []) as OpeningHours[],
              }))}
            />
            {first(raw.from) && !parsed ? <p className="text-sm text-dm-rosso-300">{t("badSearch")}</p> : null}
          </div>
        </section>

        <div className="mx-auto mt-8 grid max-w-7xl gap-6 px-5 sm:px-8">
          <div className="grid gap-1">
            <h2 className="font-display text-2xl font-semibold sm:text-3xl">{t("available", { count: free.length })}</h2>
            <p className="text-sm text-muted-foreground">
              {f.wall(browse.from)} {ar ? "←" : "→"} {f.wall(browse.to)} · {t("book.days", { days })}
            </p>
          </div>

          <RentFilters browse={browse} />

          {fleet === null ? (
            <div className="flex items-center gap-3 rounded-2xl border border-border bg-surface p-6">
              <CloudOff aria-hidden className="size-5 text-destructive" />
              {t("down")}
            </div>
          ) : shown.length === 0 ? (
            <div className="grid justify-items-center gap-3 rounded-2xl border border-dashed border-border-strong p-10 text-center text-muted-foreground">
              <p>{matching.length ? t("allBooked") : t("noMatch")}</p>
              {browse.kind || browse.auto || browse.branch ? (
                <Link href={rentBrowseHref(browse, { branch: null, kind: null, auto: false })} className="font-medium text-accent-text hover:underline">
                  {t("filters.clear")}
                </Link>
              ) : null}
            </div>
          ) : (
            <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {shown.map((car) => {
                const daily = dailyFor(days, car);
                const branch = branchById.get(car.branch_id);
                const stay = { branch: car.branch_id, returnBranch: car.branch_id, from: browse.from, to: browse.to };
                const drive = drivingLines(car.driving, td, f.money);
                return (
                  <li key={car.vehicle_id}>
                    <FleetCard
                      car={{
                        title: ar ? car.title_ar : car.title_en,
                        trim: car.trim,
                        photos: car.photos ?? [],
                        gearbox: car.transmission === "manual" ? t("manual") : t("automaticShort"),
                        fuel: label("fuel_types", car.fuel_type),
                        seats: car.seats ?? null,
                        place: branch ? `${ar ? branch.city_ar : branch.city_en} · ${ar ? branch.name_ar : branch.name_en}` : "",
                        perDay: f.money(daily),
                        total: f.money(daily * days),
                        free: car.available,
                        href: `/rent/book?${rentSearch(stay)}&vehicle=${car.vehicle_id}`,
                        terms: drive ? [drive.km, drive.fuel, ...(drive.estimate ? [drive.estimate] : [])] : [],
                      }}
                      t={{
                        perDay: t("perDayLong"),
                        total: t("totalFor", { days }),
                        book: t("bookCar"),
                        busy: t("busy"),
                        seats: t("seats", { n: car.seats ?? 0 }),
                      }}
                    />
                  </li>
                );
              })}
            </ul>
          )}
          {hidden > 0 ? (
            <Link
              href={rentBrowseHref(browse, { all: !browse.all })}
              className="inline-flex min-h-11 items-center justify-self-center text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
            >
              {browse.all ? t("hideBooked") : t("showBooked", { count: hidden })}
            </Link>
          ) : null}

          <ul className="mt-4 grid gap-4 rounded-2xl border border-border bg-surface p-6 text-sm sm:grid-cols-3">
            <li className="flex gap-3">
              <ShieldCheck aria-hidden className="size-5 shrink-0 text-accent-text" />
              {t("promise.check")}
            </li>
            <li className="flex gap-3">
              <CalendarX2 aria-hidden className="size-5 shrink-0 text-accent-text" />
              {t("promise.cancel")}
            </li>
            <li className="flex gap-3">
              <Gauge aria-hidden className="size-5 shrink-0 text-accent-text" />
              {t("promise.license")}
            </li>
          </ul>
        </div>
      </NextIntlClientProvider>
    </main>
  );
}
