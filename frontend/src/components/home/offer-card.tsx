"use client";

import { ArrowUpRight, Calendar, Clock, Fuel, Gauge } from "lucide-react";
import Image from "next/image";
import { useLocale, useTranslations } from "next-intl";
import { type CSSProperties, type PointerEvent, useEffect, useState } from "react";

import { BrandMark } from "@/components/site/brand-mark";
import { Link } from "@/i18n/navigation";
import type { ShowcaseEntry } from "@/lib/public-api";
import { useFormatters } from "@/lib/format";
import { cn } from "@/lib/utils";

import { useReducedMotion } from "./motion";

/** Where each call to action leads (pages arrive in later phases). */
function ctaHref(entry: ShowcaseEntry) {
  const id = entry.vehicle?.id;
  switch (entry.cta) {
    case "test_drive":
      return id ? `/showroom/${id}#test-drive` : "/showroom";
    case "rent":
      return "/rent";
    case "offers":
      return "/offers";
    case "sell_car":
      return "/sell";
    default:
      return id ? `/showroom/${id}` : "/showroom";
  }
}

/** Days and hours left, refreshed every minute. `null` once over or without an end date. */
function useTimeLeft(endsAt: string | null) {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    const tick = () => setNow(Date.now());
    tick();
    const id = window.setInterval(tick, 60_000);
    return () => window.clearInterval(id);
  }, []);
  if (!endsAt || now === null) return null;
  const left = new Date(endsAt).getTime() - now;
  if (left <= 0) return null;
  return { days: Math.floor(left / 86_400_000), hours: Math.floor((left % 86_400_000) / 3_600_000) };
}

/**
 * A gentle 3D tilt towards the pointer with a moving glare - mouse and pen only (never on touch), never with
 * reduced motion. Written to CSS variables, so React does not re-render on every move.
 */
function useTilt() {
  const reduced = useReducedMotion();
  const onPointerMove = (event: PointerEvent<HTMLElement>) => {
    if (reduced || event.pointerType === "touch") return;
    const node = event.currentTarget;
    const box = node.getBoundingClientRect();
    const x = (event.clientX - box.left) / box.width;
    const y = (event.clientY - box.top) / box.height;
    node.style.setProperty("--rx", `${(0.5 - y) * 7}deg`);
    node.style.setProperty("--ry", `${(x - 0.5) * 9}deg`);
    node.style.setProperty("--gx", `${x * 100}%`);
    node.style.setProperty("--gy", `${y * 100}%`);
    node.style.setProperty("--glare", "1");
  };
  const onPointerLeave = (event: PointerEvent<HTMLElement>) => {
    const node = event.currentTarget;
    node.style.setProperty("--rx", "0deg");
    node.style.setProperty("--ry", "0deg");
    node.style.setProperty("--glare", "0");
  };
  return { onPointerMove, onPointerLeave };
}

export function OfferCard({ entry, featured = false, priority = false }: { entry: ShowcaseEntry; featured?: boolean; priority?: boolean }) {
  const t = useTranslations("Home.offers");
  const locale = useLocale();
  const ar = locale === "ar";
  const { money, number } = useFormatters();
  const tilt = useTilt();
  const left = useTimeLeft(entry.offer_ends_at);

  const headline = ar ? entry.headline_ar : entry.headline_en;
  const subtitle = ar ? entry.subtitle_ar : entry.subtitle_en;
  const badge = ar ? entry.badge_ar : entry.badge_en;
  const vehicle = entry.vehicle;
  const price = entry.price;
  const discounted = price && Number(price.discount) > 0;
  const fuelKey = vehicle?.fuel_type as
    | "petrol"
    | "diesel"
    | "hybrid"
    | "mild_hybrid"
    | "plug_in_hybrid"
    | "electric"
    | "lpg"
    | "cng"
    | "hydrogen"
    | undefined;

  return (
    <article
      onPointerMove={tilt.onPointerMove}
      onPointerLeave={tilt.onPointerLeave}
      className={cn(
        "offer-card group relative isolate flex h-full flex-col overflow-hidden rounded-[var(--radius-xl)] border border-border bg-surface shadow-md",
        featured && "md:min-h-[34rem]",
      )}
      style={{ "--rx": "0deg", "--ry": "0deg", "--glare": "0" } as CSSProperties}
    >
      <div className={cn("relative overflow-hidden bg-surface-2", featured ? "aspect-[16/10] md:aspect-auto md:flex-1" : "aspect-[16/10]")}>
        {entry.image ? (
          <Image
            src={entry.image}
            alt={headline}
            fill
            unoptimized
            priority={priority}
            sizes={featured ? "(min-width: 768px) 66vw, 100vw" : "(min-width: 768px) 33vw, 100vw"}
            className="object-cover transition-transform duration-700 ease-[var(--ease-lux)] group-hover:scale-[1.04]"
          />
        ) : (
          <div className="grid size-full place-items-center bg-gradient-to-br from-surface-2 to-border text-muted-foreground">
            <BrandMark className="h-14 opacity-60" />
          </div>
        )}
        <div aria-hidden className="absolute inset-0 bg-gradient-to-t from-black/55 via-black/5 to-transparent" />
        {badge && (
          <span className="absolute start-4 top-4 rounded-full bg-accent px-3 py-1 text-xs font-semibold text-on-accent shadow-sm">
            {badge}
          </span>
        )}
        {discounted && (
          <span className="absolute end-4 top-4 rounded-full bg-black/60 px-3 py-1 text-xs font-semibold text-white backdrop-blur">
            {t("save", { amount: money(price.discount, price.currency) })}
          </span>
        )}
        {left && (
          <span className="absolute bottom-4 start-4 inline-flex items-center gap-1.5 rounded-full bg-black/55 px-3 py-1 text-xs text-white backdrop-blur">
            <Clock aria-hidden className="size-3.5" />
            {t("endsIn", { days: left.days, hours: left.hours })}
          </span>
        )}
      </div>

      <div className="flex flex-1 flex-col gap-3 p-5 sm:p-6">
        {subtitle && <p className="text-xs font-semibold tracking-wide text-accent-text">{subtitle}</p>}
        <h3 className={cn("font-semibold leading-tight", featured ? "text-3xl sm:text-4xl" : "text-xl")}>{headline}</h3>
        {vehicle && (
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground">
            <li className="inline-flex items-center gap-1.5">
              <Calendar aria-hidden className="size-4" />
              {vehicle.year}
            </li>
            <li className="inline-flex items-center gap-1.5">
              <Gauge aria-hidden className="size-4" />
              {t("km", { km: number(vehicle.mileage_km) })}
            </li>
            {fuelKey && (
              <li className="inline-flex items-center gap-1.5">
                <Fuel aria-hidden className="size-4" />
                {t(`fuel.${fuelKey}`)}
              </li>
            )}
          </ul>
        )}

        <div className="mt-auto flex flex-wrap items-end justify-between gap-3 pt-2">
          {price ? (
            <p className="flex flex-wrap items-baseline gap-x-2">
              <span className={cn("font-semibold tabular", featured ? "text-3xl" : "text-2xl")}>
                {money(price.final_price, price.currency)}
              </span>
              {discounted && (
                <s className="text-sm text-muted-foreground tabular">
                  <span className="sr-only">{t("was")} </span>
                  {money(price.list_price, price.currency)}
                </s>
              )}
            </p>
          ) : (
            <span />
          )}
          <Link
            href={ctaHref(entry)}
            className="inline-flex min-h-11 items-center gap-1.5 rounded-full bg-primary px-5 text-sm font-medium text-on-primary transition-colors hover:bg-primary-hover after:absolute after:inset-0 after:content-['']"
          >
            {t(`cta.${entry.cta as "view_car" | "test_drive" | "rent" | "offers" | "sell_car"}`)}
            <ArrowUpRight aria-hidden className="size-4 rtl:-scale-x-100" />
          </Link>
        </div>
      </div>
      <span aria-hidden className="offer-glare pointer-events-none absolute inset-0" />
    </article>
  );
}
