"use client";

import { Cog, Fuel, Gauge, MapPin } from "lucide-react";
import Image from "next/image";
import { useLocale, useTranslations } from "next-intl";

import { BrandMark } from "@/components/site/brand-mark";
import { Link } from "@/i18n/navigation";
import { useFormatters } from "@/lib/format";
import type { VehicleCard as Vehicle } from "@/lib/public-api";
import { cn } from "@/lib/utils";

import type { Labels } from "./labels";

export type { Labels };

/** A vocabulary value in the visitor's language (falls back to the raw value). */
export function useLabel(labels: Labels) {
  const ar = useLocale() === "ar";
  return (group: string, value: string | null | undefined) => {
    if (!value) return "";
    const option = labels[group]?.[value];
    return option ? (ar ? option.ar : option.en) : value;
  };
}

/** Doctor grade colours: A green, B blue, C amber, below that red. */
export function gradeClass(grade: string | null | undefined) {
  switch (grade) {
    case "A":
      return "bg-success/15 text-success";
    case "B":
      return "bg-info/15 text-info";
    case "C":
      return "bg-amber-500/15 text-amber-700 dark:text-amber-400";
    default:
      return "bg-destructive/15 text-destructive";
  }
}

/** One car in the showroom grid: photo, name, price, the three facts people compare first, Doctor score. */
export function VehicleCard({ vehicle, labels, branch, priority }: { vehicle: Vehicle; labels: Labels; branch?: string; priority?: boolean }) {
  const t = useTranslations("Showroom");
  const ar = useLocale() === "ar";
  const label = useLabel(labels);
  const { money, number } = useFormatters();
  const name = `${ar ? vehicle.make.name_ar : vehicle.make.name_en} ${ar ? vehicle.model.name_ar : vehicle.model.name_en}`;
  const reserved = vehicle.status !== "available";

  return (
    <Link
      href={`/showroom/${vehicle.id}`}
      className="group flex h-full flex-col overflow-hidden rounded-[var(--radius-xl)] border border-border bg-surface shadow-sm transition-[border-color,box-shadow,transform] duration-300 hover:-translate-y-1 hover:border-border-strong hover:shadow-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
    >
      <div className="relative aspect-[16/10] overflow-hidden bg-surface-2">
        {vehicle.cover_photo ? (
          <Image
            src={vehicle.cover_photo}
            alt={name}
            fill
            priority={priority}
            sizes="(min-width: 1280px) 400px, (min-width: 768px) 45vw, 100vw"
            className="object-cover transition-transform duration-700 ease-[var(--ease-lux)] group-hover:scale-105"
          />
        ) : (
          <div className="grid size-full place-items-center text-muted-foreground">
            <BrandMark className="h-8 opacity-40" />
          </div>
        )}
        <div className="absolute inset-x-3 top-3 flex items-start justify-between gap-2">
          <span className="rounded-full bg-black/55 px-2.5 py-1 text-xs font-medium text-white backdrop-blur">
            {label("conditions", vehicle.condition)}
          </span>
          {reserved && <span className="rounded-full bg-amber-400 px-2.5 py-1 text-xs font-semibold text-black">{t("reserved")}</span>}
        </div>
      </div>

      <div className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="line-clamp-2 text-lg leading-snug font-semibold text-balance">{name}</h3>
            <p className="text-sm text-muted-foreground">
              {vehicle.year}
              {vehicle.trim ? ` · ${vehicle.trim}` : ""}
            </p>
          </div>
          {vehicle.doctor_score != null && (
            <span
              title={t("doctorScore")}
              className={cn("shrink-0 rounded-[var(--radius-md)] px-2 py-1 text-center text-xs font-semibold leading-tight", gradeClass(vehicle.doctor_grade))}
            >
              <span className="block text-base">{vehicle.doctor_grade}</span>
              {vehicle.doctor_score}/100
            </span>
          )}
        </div>

        <ul className="mb-4 mt-4 grid grid-cols-3 gap-2 text-xs text-muted-foreground">
          <li className="flex items-center gap-1.5">
            <Gauge aria-hidden className="size-4 shrink-0" />
            <span className="truncate">
              {number(vehicle.mileage_km ?? 0)} {t("km")}
            </span>
          </li>
          <li className="flex items-center gap-1.5">
            <Fuel aria-hidden className="size-4 shrink-0" />
            <span className="truncate">{label("fuel_types", vehicle.fuel_type)}</span>
          </li>
          <li className="flex items-center gap-1.5">
            <Cog aria-hidden className="size-4 shrink-0" />
            <span className="truncate">{label("transmissions", vehicle.transmission)}</span>
          </li>
        </ul>

        <div className="mt-auto flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-t border-border pt-4">
          <p className="whitespace-nowrap font-display text-xl font-semibold" dir={vehicle.list_price ? "ltr" : undefined}>{vehicle.list_price ? money(vehicle.list_price, vehicle.currency) : t("priceOnRequest")}</p>
          {branch && (
            <p className="flex min-w-0 items-center gap-1 whitespace-nowrap text-xs text-muted-foreground">
              <MapPin aria-hidden className="size-3.5" />
              {branch}
            </p>
          )}
        </div>
      </div>
    </Link>
  );
}
