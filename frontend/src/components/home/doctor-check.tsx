"use client";

import {
  Armchair,
  BatteryCharging,
  Car,
  CircleDot,
  ClipboardCheck,
  Cog,
  Disc,
  Gauge,
  Lightbulb,
  type LucideIcon,
  Route,
  Settings,
  ShieldCheck,
  Zap,
} from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { CSSProperties } from "react";

import { Link } from "@/i18n/navigation";
import type { CheckCategory } from "@/lib/public-api";

import { CountUp, RiseGroup, useInView } from "./rise";

const ICONS: Record<string, LucideIcon> = {
  structure: Car,
  glass_lights: Lightbulb,
  engine: Cog,
  transmission: Settings,
  ev_hybrid: BatteryCharging,
  brakes: Disc,
  suspension_steering: Gauge,
  tyres_wheels: CircleDot,
  electrical: Zap,
  interior: Armchair,
  road_test: Route,
};

const RING = 2 * Math.PI * 88;

/**
 * The Doctor Check: a ring that fills while it counts to the real number of check points, beside the real
 * categories (from the catalog) with how many checks each holds.
 */
export function DoctorCheck({ categories }: { categories: CheckCategory[] }) {
  const t = useTranslations("Home.check");
  const ar = useLocale() === "ar";
  const total = categories.reduce((sum, category) => sum + category.items.length, 0) || 91;
  const { ref: ringRef, shown: ringShown } = useInView<SVGSVGElement>();

  return (
    <section aria-labelledby="check-title" className="relative overflow-hidden py-24 sm:py-32">
      <div className="mx-auto grid max-w-7xl gap-14 px-5 sm:px-8 lg:grid-cols-[0.9fr_1.1fr] lg:items-center">
        <div>
          <p className="text-sm font-semibold tracking-wide text-accent-text">{t("eyebrow")}</p>
          <h2 id="check-title" className="mt-3 text-4xl font-semibold sm:text-5xl">
            {t("title", { total })}
          </h2>
          <p className="mt-5 max-w-lg leading-8 text-muted-foreground">{t("body")}</p>

          <div className="mt-10 flex items-center gap-8">
            <div className="relative grid size-48 shrink-0 place-items-center">
              <svg ref={ringRef} viewBox="0 0 200 200" aria-hidden className="absolute inset-0 -rotate-90">
                <circle cx="100" cy="100" r="88" fill="none" strokeWidth="10" className="stroke-border" />
                <circle
                  cx="100"
                  cy="100"
                  r="88"
                  fill="none"
                  strokeWidth="10"
                  strokeLinecap="round"
                  className="stroke-accent transition-[stroke-dashoffset] duration-[1600ms] ease-[var(--ease-lux)]"
                  style={{ strokeDasharray: RING, strokeDashoffset: ringShown ? 0 : RING }}
                />
              </svg>
              <p className="text-center">
                <CountUp value={total} className="block font-display text-6xl font-bold tabular" />
                <span className="text-sm text-muted-foreground">{t("points")}</span>
              </p>
            </div>
            <ul className="grid gap-3 text-sm">
              {(["report", "verify", "grade"] as const).map((key) => (
                <li key={key} className="flex items-start gap-2">
                  <ShieldCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-accent-text" />
                  {t(`facts.${key}`)}
                </li>
              ))}
            </ul>
          </div>
          <Link
            href="/doctor-check/verify"
            className="mt-8 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-accent-text underline-offset-4 hover:underline"
          >
            <ClipboardCheck aria-hidden className="size-4" />
            {t("verifyLink")}
          </Link>
        </div>

        <RiseGroup as="ul" className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {categories.map((category, index) => {
            const Icon = ICONS[category.code] ?? ClipboardCheck;
            return (
              <li
                key={category.code}
                data-rise
                style={{ "--i": index } as CSSProperties}
                className="rounded-[var(--radius-lg)] border border-border bg-surface p-4 shadow-sm transition-colors hover:border-border-strong"
              >
                <Icon aria-hidden className="size-6 text-accent-text" />
                <p className="mt-3 font-semibold leading-snug">{ar ? category.ar : category.en}</p>
                <p className="mt-1 text-sm text-muted-foreground">{t("checks", { count: category.items.length })}</p>
              </li>
            );
          })}
        </RiseGroup>
      </div>
    </section>
  );
}
