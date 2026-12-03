import { ChevronLeft, ChevronRight, CloudOff } from "lucide-react";
import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";
import type { ReactNode } from "react";

import { Filters } from "@/components/showroom/filters";
import { labelTables } from "@/components/showroom/labels";
import { VehicleCard } from "@/components/showroom/vehicle-card";
import { buttonVariants } from "@/components/ui/button";
import { clientMessages } from "@/i18n/client-messages";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { getBranches, getFacets, getModels, getOptions, getShowroom } from "@/lib/public-api";
import { type ShowroomQuery, backendQuery, parseShowroomQuery, showroomHref } from "@/lib/showroom-query";
import { cn } from "@/lib/utils";

type Props = LocaleParams & { searchParams: Promise<Record<string, string | string[] | undefined>> };

export async function generateMetadata(props: Props): Promise<Metadata> {
  await resolveLocale(props);
  const t = await getTranslations("Showroom");
  return { title: t("title"), description: t("subtitle") };
}

/** The showroom: every listed car, filtered and sorted through the URL, read on the server. */
export default async function ShowroomPage(props: Props) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const query = parseShowroomQuery(await props.searchParams);
  const t = await getTranslations("Showroom");
  const makeId = query.filters.make_id ? Number(query.filters.make_id) : null;
  const [page, facets, options, branches, models] = await Promise.all([
    getShowroom(backendQuery(query)),
    getFacets(),
    getOptions(),
    getBranches(),
    makeId ? getModels(makeId) : Promise.resolve(null),
  ]);
  const labels = labelTables(options);
  const branchName = new Map((branches ?? []).map((b) => [b.id, ar ? b.name_ar : b.name_en]));

  return (
    <main id="main" className="min-h-dvh bg-background pb-24 pt-28 sm:pt-32">
      <NextIntlClientProvider messages={await clientMessages("Showroom")}>
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <header className="max-w-2xl">
            <p className="text-sm font-semibold tracking-wide text-accent-text">{t("eyebrow")}</p>
            <h1 className="mt-3 text-4xl font-semibold sm:text-5xl">{t("title")}</h1>
            <p className="mt-3 text-muted-foreground">{t("subtitle")}</p>
          </header>

          <div className="mt-8 grid gap-6">
            <Filters
              query={query}
              facets={facets}
              models={models ?? []}
              branches={branches ?? []}
              options={{
                body_types: options?.body_types ?? [],
                fuel_types: options?.fuel_types ?? [],
                transmissions: options?.transmissions ?? [],
                conditions: options?.conditions ?? [],
              }}
              count={page ? page.count : null}
            />

            <section aria-labelledby="results-title" className="min-w-0">
              <h2 id="results-title" aria-live="polite" className="font-display text-2xl font-semibold">
                {page ? t("count", { count: page.count }) : t("unavailableTitle")}
              </h2>

              {!page ? (
                <State icon={<CloudOff aria-hidden className="size-6" />} title={t("unavailableTitle")} body={t("unavailableBody")} />
              ) : page.items.length === 0 ? (
                <State
                  title={t("emptyTitle")}
                  body={t("emptyBody")}
                  action={
                    <Link href="/showroom" className={buttonVariants({ variant: "outline", className: "mt-6 " })}>
                      {t("filters.clear")}
                    </Link>
                  }
                />
              ) : (
                <ul className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
                  {page.items.map((vehicle, index) => (
                    <li key={vehicle.id}>
                      <VehicleCard vehicle={vehicle} labels={labels} branch={branchName.get(vehicle.branch_id)} priority={index < 4} />
                    </li>
                  ))}
                </ul>
              )}

              {page && page.pages > 1 && (
                <Pagination
                  query={query}
                  pages={page.pages}
                  labels={{ prev: t("prev"), next: t("next"), nav: t("pages"), page: (n) => t("pageN", { n }) }}
                />
              )}
            </section>
          </div>
        </div>
      </NextIntlClientProvider>
    </main>
  );
}

function State({ title, body, icon, action }: { title: string; body: string; icon?: ReactNode; action?: ReactNode }) {
  return (
    <div className="mt-6 grid place-items-center rounded-[var(--radius-xl)] border border-dashed border-border-strong bg-surface px-6 py-16 text-center">
      {icon && <span className="mb-4 grid size-12 place-items-center rounded-full bg-surface-2 text-muted-foreground">{icon}</span>}
      <p className="text-lg font-semibold">{title}</p>
      <p className="mt-2 max-w-sm text-sm text-muted-foreground">{body}</p>
      {action}
    </div>
  );
}

function Pagination({ query, pages, labels }: { query: ShowroomQuery; pages: number; labels: { prev: string; next: string; nav: string; page: (n: number) => string } }) {
  const current = Math.min(query.page, pages);
  const numbers = Array.from({ length: pages }, (_, i) => i + 1).filter((n) => n === 1 || n === pages || Math.abs(n - current) <= 1);
  const item = "grid h-11 min-w-11 place-items-center rounded-full px-3 text-sm font-medium transition-colors";
  return (
    <nav aria-label={labels.nav} className="mt-12 flex items-center justify-center gap-1.5">
      {current > 1 && (
        <Link href={showroomHref(query, { page: String(current - 1) })} className={cn(item, "hover:bg-surface-2")} aria-label={labels.prev}>
          <ChevronLeft aria-hidden className="size-4 rtl:-scale-x-100" />
        </Link>
      )}
      {numbers.map((n, i) => (
        <span key={n} className="flex items-center gap-1.5">
          {i > 0 && n - numbers[i - 1] > 1 && (
            <span aria-hidden className="px-1 text-muted-foreground">
              …
            </span>
          )}
          <Link
            href={showroomHref(query, { page: String(n) })}
            aria-label={labels.page(n)}
            aria-current={n === current ? "page" : undefined}
            className={cn(item, n === current ? "bg-primary text-on-primary" : "hover:bg-surface-2")}
          >
            {n}
          </Link>
        </span>
      ))}
      {current < pages && (
        <Link href={showroomHref(query, { page: String(current + 1) })} className={cn(item, "hover:bg-surface-2")} aria-label={labels.next}>
          <ChevronRight aria-hidden className="size-4 rtl:-scale-x-100" />
        </Link>
      )}
    </nav>
  );
}
