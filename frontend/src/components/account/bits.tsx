import { CarFront, CircleAlert } from "lucide-react";
import type { ReactNode } from "react";

import { Link } from "@/i18n/navigation";
import type { CarRef } from "@/lib/account/server";
import { cn } from "@/lib/utils";

/** Server-safe building blocks shared by the account pages. */

export type Tone = "neutral" | "info" | "success" | "warning" | "danger";

const TONES: Record<Tone, string> = {
  neutral: "border-border bg-surface-2 text-muted-foreground",
  info: "border-accent/25 bg-accent/10 text-accent-text",
  success: "border-success/30 bg-success/10 text-success",
  warning: "border-amber-500/30 bg-amber-500/12 text-amber-700 dark:text-amber-300",
  danger: "border-destructive/30 bg-destructive/10 text-destructive",
};

export function StatusPill({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-semibold", TONES[tone])}>
      <span aria-hidden className="size-1.5 rounded-full bg-current" />
      {children}
    </span>
  );
}

export function PageHeader({ title, subtitle, action }: { title: ReactNode; subtitle?: ReactNode; action?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="grid gap-2">
        <h1 className="font-display text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
        {subtitle ? <p className="max-w-2xl text-muted-foreground">{subtitle}</p> : null}
      </div>
      {action}
    </header>
  );
}

export function Section({ title, children, id }: { title: ReactNode; children: ReactNode; id?: string }) {
  return (
    <section aria-labelledby={id} className="grid gap-4">
      <h2 id={id} className="font-display text-2xl font-semibold">
        {title}
      </h2>
      {children}
    </section>
  );
}

export function EmptyState({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="grid justify-items-center gap-4 rounded-2xl border border-dashed border-border-strong px-6 py-10 text-center">
      <p className="max-w-sm text-muted-foreground">{children}</p>
      {action}
    </div>
  );
}

export function LoadError({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-xl border border-border bg-surface p-5">
      <CircleAlert className="mt-0.5 size-5 shrink-0 text-destructive" aria-hidden />
      <p>{children}</p>
    </div>
  );
}

/** A row card: car thumbnail + title on the reading side, details and actions after. */
export function ItemCard({
  car,
  fallbackTitle,
  status,
  children,
  actions,
}: {
  car?: CarRef;
  fallbackTitle: string;
  status?: ReactNode;
  children?: ReactNode;
  actions?: ReactNode;
}) {
  const title = car?.title ? `${car.title}${car.year ? ` ${car.year}` : ""}` : fallbackTitle;
  return (
    <article className="grid gap-4 rounded-2xl border border-border bg-surface p-4 shadow-sm sm:grid-cols-[7rem_minmax(0,1fr)] sm:p-5">
      <div className="relative aspect-[4/3] overflow-hidden rounded-xl bg-surface-2 sm:aspect-auto sm:h-24">
        {car?.cover ? (
          // eslint-disable-next-line @next/next/no-img-element -- backend media, sizes vary
          <img src={car.cover} alt="" className="absolute inset-0 size-full object-cover" loading="lazy" />
        ) : (
          <CarFront aria-hidden className="absolute inset-0 m-auto size-8 text-muted-foreground" />
        )}
      </div>
      <div className="grid min-w-0 gap-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <h3 className="min-w-0 font-semibold">
            {car?.listed ? (
              <Link href={`/showroom/${car.id}`} className="hover:text-accent-text hover:underline">
                {title}
              </Link>
            ) : (
              title
            )}
          </h3>
          {status}
        </div>
        {children ? <div className="text-sm text-muted-foreground">{children}</div> : null}
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
    </article>
  );
}

/** Label/value pairs in a compact grid. */
export function Facts({ items }: { items: { label: ReactNode; value: ReactNode }[] }) {
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-3">
      {items.map(({ label, value }, index) => (
        <div key={index} className="grid gap-0.5">
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="font-medium text-foreground">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
