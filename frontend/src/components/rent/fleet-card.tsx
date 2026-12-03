import Image from "next/image";
import { CarFront, Cog, Fuel, Gauge, MapPin, Users } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

const SIZES = "(min-width: 1280px) 400px, (min-width: 768px) 45vw, 100vw";

export interface FleetCardData {
  title: string;
  trim: string;
  photos: string[];
  gearbox: string;
  fuel: string;
  seats: number | null;
  place: string;
  /** What driving costs beyond the day price (km allowance, fuel policy, estimated fuel per 100 km). */
  terms: string[];
  perDay: string;
  total: string;
  free: boolean | null;
  href: string;
}

/**
 * One rental car: its photo (the second one shows on hover), what matters for a rental at a glance, the
 * day price and the price of the whole stay, and one button. A car booked for the stay is shown muted.
 */
export function FleetCard({ car, t }: { car: FleetCardData; t: Record<"perDay" | "total" | "book" | "busy" | "seats", string> }) {
  const busy = car.free === false;
  const [cover, second] = car.photos;
  return (
    <article
      className={cn(
        "group relative flex h-full flex-col overflow-hidden rounded-[var(--radius-xl)] border border-border bg-surface shadow-sm transition-[transform,box-shadow] duration-300 ease-[var(--ease-lux)]",
        busy ? "opacity-55" : "hover:-translate-y-1 hover:shadow-lg",
      )}
    >
      <div className="relative aspect-[16/10] overflow-hidden bg-surface-2">
        {cover ? (
          <>
            {/* Resized and converted by next/image (originals are 300-600 KB): the fleet list loads a fraction. */}
            <Image src={cover} alt={car.title} fill sizes={SIZES} className="object-cover transition-transform duration-700 group-hover:scale-105" />
            {second ? (
              <Image src={second} alt="" aria-hidden fill sizes={SIZES} className="object-cover opacity-0 transition-opacity duration-500 group-hover:opacity-100" />
            ) : null}
          </>
        ) : (
          <CarFront aria-hidden className="absolute inset-0 m-auto size-20 text-foreground/15" strokeWidth={1.2} />
        )}
        {busy ? <span className="absolute end-3 top-3 rounded-full bg-destructive px-3 py-1 text-xs font-semibold text-on-destructive">{t.busy}</span> : null}
      </div>

      <div className="flex flex-1 flex-col gap-4 p-5">
        <div>
          <h3 className="text-lg font-semibold leading-snug">
            {busy ? (
              car.title
            ) : (
              <Link href={car.href} className="after:absolute after:inset-0 after:rounded-[var(--radius-xl)] focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:outline-ring">
                {car.title}
              </Link>
            )}
          </h3>
          {car.trim ? <p className="text-sm text-muted-foreground">{car.trim}</p> : null}
        </div>

        <ul className="flex flex-wrap gap-x-4 gap-y-1.5 text-sm text-muted-foreground">
          <li className="inline-flex items-center gap-1.5">
            <Cog aria-hidden className="size-4" />
            {car.gearbox}
          </li>
          {car.seats ? (
            <li className="inline-flex items-center gap-1.5">
              <Users aria-hidden className="size-4" />
              {t.seats}
            </li>
          ) : null}
          <li className="inline-flex items-center gap-1.5">
            <Fuel aria-hidden className="size-4" />
            {car.fuel}
          </li>
          <li className="inline-flex items-center gap-1.5">
            <MapPin aria-hidden className="size-4" />
            {car.place}
          </li>
        </ul>

        {car.terms.length ? (
          <ul className="grid gap-1 rounded-lg bg-surface-2/70 px-3 py-2.5 text-[13px] leading-snug text-muted-foreground">
            {car.terms.map((line) => (
              <li key={line} className="flex gap-2">
                <Gauge aria-hidden className="mt-0.5 size-3.5 shrink-0 opacity-70" />
                {line}
              </li>
            ))}
          </ul>
        ) : null}

        <div className="mt-auto flex items-end justify-between gap-3 border-t border-border pt-4">
          <p className="grid">
            <span className="font-display text-2xl font-semibold" dir="ltr">
              {car.perDay}
            </span>
            <span className="text-xs text-muted-foreground">{t.perDay}</span>
          </p>
          <p className="grid text-end">
            <span className="font-semibold" dir="ltr">
              {car.total}
            </span>
            <span className="text-xs text-muted-foreground">{t.total}</span>
          </p>
        </div>
        <span className={cn(buttonVariants({ variant: busy ? "secondary" : "accent" }), "relative z-0 ")} aria-hidden>
          {busy ? t.busy : t.book}
        </span>
      </div>
    </article>
  );
}
