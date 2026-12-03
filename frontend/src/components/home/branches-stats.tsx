import { Clock, MapPin, Phone } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import type { CSSProperties } from "react";

import type { Branch } from "@/lib/public-api";

import { CountUp, RiseGroup } from "./rise";

/** Weekday numbers as the backend sends them (0 = Monday). */
const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6];
const hhmm = (value: string) => value.slice(0, 5);

/** "Open 09:00–20:00 · Thursday until 17:00 · closed Friday": the usual hours, the days that differ, the closed days. */
function weekSummary(branch: Branch, dayName: (weekday: number) => string, t: (key: string, values?: Record<string, string>) => string) {
  const open = branch.hours ?? [];
  if (!open.length) return null;
  const counts = new Map<string, number>();
  for (const day of open) counts.set(`${day.opens}|${day.closes}`, (counts.get(`${day.opens}|${day.closes}`) ?? 0) + 1);
  const usual = [...counts.entries()].sort((a, b) => b[1] - a[1])[0][0];
  const [opens, closes] = usual.split("|");
  const parts = [t("hours", { from: hhmm(opens), to: hhmm(closes) })];
  for (const day of open.filter((row) => `${row.opens}|${row.closes}` !== usual)) {
    parts.push(
      day.opens === opens
        ? t("dayUntil", { day: dayName(day.weekday), to: hhmm(day.closes) })
        : t("dayHours", { day: dayName(day.weekday), from: hhmm(day.opens), to: hhmm(day.closes) }),
    );
  }
  const closed = WEEKDAYS.filter((weekday) => !open.some((day) => day.weekday === weekday));
  if (closed.length) parts.push(t("closedOn", { days: closed.map(dayName).join("، ") }));
  return parts.join(" · ");
}

/**
 * Real numbers only: cars on display now, branches, check points, the offer's validity - then every branch with
 * its city, address, phone and hours.
 */
export async function BranchesStats({ branches, carsListed, checkPoints }: { branches: Branch[]; carsListed: number | null; checkPoints: number }) {
  const t = await getTranslations("Home.branches");
  const locale = await getLocale();
  const ar = locale === "ar";
  const dayName = (weekday: number) =>
    new Intl.DateTimeFormat(locale, { weekday: "long" }).format(new Date(Date.UTC(2024, 0, 1 + weekday))); // 2024-01-01 was a Monday

  type StatKey = "cars" | "branches" | "points" | "hours";
  const stats: { key: StatKey; value: number }[] = [
    ...(carsListed !== null ? [{ key: "cars" as const, value: carsListed }] : []),
    { key: "branches", value: branches.length },
    { key: "points", value: checkPoints },
    { key: "hours", value: 72 },
  ];

  return (
    <section aria-labelledby="branches-title" className="bg-surface-2 py-24 sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <RiseGroup as="ul" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {stats.map(({ key, value }, index) => (
            <li
              key={key}
              data-rise
              style={{ "--i": index } as CSSProperties}
              className="rounded-[var(--radius-lg)] border border-border bg-surface p-6 text-center shadow-sm"
            >
              <CountUp value={value} className="block font-display text-5xl font-bold text-accent-text tabular" />
              <span className="mt-2 block text-sm text-muted-foreground">{t(`stats.${key}`)}</span>
            </li>
          ))}
        </RiseGroup>

        <div className="mt-20 max-w-2xl">
          <p className="text-sm font-semibold tracking-wide text-accent-text">{t("eyebrow")}</p>
          <h2 id="branches-title" className="mt-3 text-4xl font-semibold sm:text-5xl">
            {t("title")}
          </h2>
          <p className="mt-4 text-muted-foreground">{t("body")}</p>
        </div>

        <RiseGroup as="ul" className="mt-10 grid gap-5 md:grid-cols-3">
          {branches.map((branch, index) => {
            const week = weekSummary(branch, dayName, (key, values) => t(key as "hours", values as never));
            return (
              <li
                key={branch.id}
                data-rise
                style={{ "--i": index } as CSSProperties}
                className="flex flex-col gap-4 rounded-[var(--radius-xl)] border border-border bg-surface p-6 shadow-sm"
              >
                <div>
                  <p className="text-sm text-accent-text">{ar ? branch.city_ar : branch.city_en}</p>
                  <h3 className="mt-1 text-2xl font-semibold">{ar ? branch.name_ar : branch.name_en}</h3>
                </div>
                <p className="flex gap-2 text-sm text-muted-foreground">
                  <MapPin aria-hidden className="mt-0.5 size-4 shrink-0" />
                  {ar ? branch.address_ar : branch.address_en}
                </p>
                {week && (
                  <p className="flex gap-2 text-sm text-muted-foreground">
                    <Clock aria-hidden className="mt-0.5 size-4 shrink-0" />
                    {week}
                  </p>
                )}
                {branch.phone && (
                  <a
                    href={`tel:${branch.phone}`}
                    dir="ltr"
                    className="mt-auto inline-flex min-h-11 items-center gap-2 self-start rounded-full border border-border px-4 text-sm font-medium transition-colors hover:border-border-strong"
                  >
                    <Phone aria-hidden className="size-4" />
                    {branch.phone}
                  </a>
                )}
              </li>
            );
          })}
        </RiseGroup>
      </div>
    </section>
  );
}
