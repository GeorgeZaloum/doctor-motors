import { ChevronLeft, CloudOff, Cog, Fuel, Gauge, MapPin, Phone, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { NextIntlClientProvider } from "next-intl";
import { getFormatter, getTranslations } from "next-intl/server";
import type { ReactNode } from "react";

import { CarActions } from "@/components/showroom/car-actions";
import { DoctorReport } from "@/components/showroom/doctor-report";
import { Gallery } from "@/components/showroom/gallery";
import { type Labels, labelTables } from "@/components/showroom/labels";
import { VehicleCard } from "@/components/showroom/vehicle-card";
import { buttonVariants } from "@/components/ui/button";
import { clientMessages } from "@/i18n/client-messages";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { type Branch, type VehicleDetail, getBranches, getOptions, getReport, getShowroom, getVehicle } from "@/lib/public-api";
import { formatMoney } from "@/lib/money";
import { cn } from "@/lib/utils";

type Props = { params: Promise<{ locale: string; id: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> };

function vehicleId(raw: string) {
  return /^\d{1,9}$/.test(raw) ? Number(raw) : null;
}

const carName = (v: VehicleDetail, ar: boolean) => `${ar ? v.make.name_ar : v.make.name_en} ${ar ? v.model.name_ar : v.model.name_en}`;

export async function generateMetadata(props: Props): Promise<Metadata> {
  const locale = await resolveLocale(props as LocaleParams);
  const id = vehicleId((await props.params).id);
  const result = id ? await getVehicle(id) : null;
  if (result?.state !== "ok") return {};
  const v = result.vehicle;
  const t = await getTranslations("Car");
  const title = `${carName(v, locale === "ar")} ${v.year}`;
  return {
    title,
    description: t("metaDescription", { name: title }),
    openGraph: v.cover_photo ? { images: [v.cover_photo] } : undefined,
  };
}

/** A car's public page, read on the server; the CTAs lead to the reservation / test-drive flows (F3-F4). */
export default async function CarPage(props: Props) {
  const locale = await resolveLocale(props as LocaleParams);
  const ar = locale === "ar";
  const id = vehicleId((await props.params).id);
  if (!id) notFound();
  const intent = (await props.searchParams).intent;
  const t = await getTranslations("Car");
  const format = await getFormatter();

  const [result, report, options, branches] = await Promise.all([getVehicle(id), getReport(id), getOptions(), getBranches()]);
  if (result.state === "missing") notFound();
  if (result.state === "down") return <Unavailable title={t("downTitle")} body={t("downBody")} back={t("back")} />;

  const v = result.vehicle;
  const labels = labelTables(options);
  const label = (group: string, value?: string | null) => (value ? (labels[group]?.[value]?.[ar ? "ar" : "en"] ?? value) : "");
  const name = carName(v, ar);
  const branch = branches?.find((b) => b.id === v.branch_id);
  const branchName = new Map((branches ?? []).map((b) => [b.id, ar ? b.name_ar : b.name_en]));
  const money = (value: string) => formatMoney(value, v.currency);
  const num = (value: number) => format.number(value, { numberingSystem: "latn" });
  const reserved = v.status !== "available";

  const similarPage = await getShowroom(new URLSearchParams({ body_type: v.body_type, page_size: "4", sort: "newest" }));
  const similar = (similarPage?.items ?? []).filter((car) => car.id !== v.id).slice(0, 3);

  const specs = specGroups(v, { t, label, num });
  const description = ar ? v.description_ar : v.description_en;
  const featureGroups = groupFeatures(v.features, labels, ar);

  return (
    <main id="main" className="min-h-dvh bg-background pb-32 pt-24 sm:pt-28 lg:pb-24">
      <NextIntlClientProvider messages={await clientMessages("Car", "Showroom", "Errors")}>
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <nav aria-label={t("breadcrumb")} className="mb-6 text-sm">
            <Link href="/showroom" className="inline-flex min-h-11 items-center gap-1 text-muted-foreground hover:text-foreground">
              <ChevronLeft aria-hidden className="size-4 rtl:-scale-x-100" />
              {t("back")}
            </Link>
          </nav>

          <div className="grid gap-8 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <Gallery photos={v.photos.map((p) => ({ id: p.id, url: p.url, caption: p.caption }))} name={name} />
            </div>

            <aside className="lg:col-span-5">
              <div className="rounded-[var(--radius-xl)] border border-border bg-surface p-6 shadow-sm lg:sticky lg:top-24 sm:p-7">
                <div className="flex flex-wrap gap-2">
                  <span className="rounded-full bg-surface-2 px-3 py-1 text-xs font-medium">{label("conditions", v.condition)}</span>
                  {reserved && <span className="rounded-full bg-amber-400 px-3 py-1 text-xs font-semibold text-black">{t("reserved")}</span>}
                </div>
                <h1 className="mt-4 text-3xl font-semibold sm:text-4xl">{name}</h1>
                <p className="mt-1 text-muted-foreground">
                  {v.year}
                  {v.trim ? ` · ${v.trim}` : ""} · {label("body_types", v.body_type)}
                </p>
                <p className="mt-6 whitespace-nowrap font-display text-4xl font-semibold" dir={v.list_price ? "ltr" : undefined}>
                  {v.list_price ? money(v.list_price) : t("priceOnRequest")}
                </p>
                <p className="mt-1 text-sm text-muted-foreground">{t("priceNote")}</p>

                <ul className="mt-6 grid grid-cols-3 gap-3 text-center text-sm">
                  <Fact icon={<Gauge aria-hidden className="size-5" />} value={`${num(v.mileage_km ?? 0)} ${t("km")}`} label={t("facts.mileage")} />
                  <Fact icon={<Fuel aria-hidden className="size-5" />} value={label("fuel_types", v.fuel_type)} label={t("facts.fuel")} />
                  <Fact icon={<Cog aria-hidden className="size-5" />} value={label("transmissions", v.transmission)} label={t("facts.gearbox")} />
                </ul>

                {v.doctor_score != null && (
                  <a href="#doctor-check" className="mt-6 flex items-center justify-between gap-3 rounded-[var(--radius-md)] bg-success/10 px-4 py-3 text-sm transition-colors hover:bg-success/15">
                    <span className="flex items-center gap-2 font-medium text-success">
                      <ShieldCheck aria-hidden className="size-5" />
                      {t("doctorLink", { grade: v.doctor_grade ?? "", score: v.doctor_score })}
                    </span>
                    <ChevronLeft aria-hidden className="size-4 -rotate-90 text-success" />
                  </a>
                )}

                <div id="test-drive" className="mt-6 grid gap-3 scroll-mt-28">
                  <CarActions
                    vehicleId={v.id}
                    reserved={reserved}
                    hours={branch?.hours ?? []}
                    intent={intent === "reserve" || intent === "test_drive" ? intent : null}
                  />
                  {branch?.phone && (
                    <a href={`tel:${branch.phone}`} className={buttonVariants({ variant: "ghost", className: undefined })}>
                      <Phone aria-hidden />
                      <span dir="ltr">{branch.phone}</span>
                    </a>
                  )}
                </div>
                <p className="mt-4 text-xs text-muted-foreground">
                  {t("stock", { stock: v.stock_number })} · {t("vin", { vin: v.vin_tail })}
                </p>
              </div>
            </aside>
          </div>

          <div className="mt-14 grid gap-14 lg:grid-cols-12">
            <div className="grid gap-14 lg:col-span-7">
              {description && (
                <Section title={t("about")}>
                  <p className="whitespace-pre-line leading-8 text-muted-foreground">{description}</p>
                </Section>
              )}

              <Section title={t("specs")}>
                <div className="grid gap-6 sm:grid-cols-2">
                  {specs.map((group) => (
                    <div key={group.title} className="rounded-[var(--radius-xl)] border border-border bg-surface p-5">
                      <h3 className="font-sans text-sm font-semibold text-accent-text">{group.title}</h3>
                      <dl className="mt-3 divide-y divide-border text-sm">
                        {group.rows.map(([term, value]) => (
                          <div key={term} className="flex justify-between gap-4 py-2.5">
                            <dt className="text-muted-foreground">{term}</dt>
                            <dd className="text-end font-medium">{value}</dd>
                          </div>
                        ))}
                      </dl>
                    </div>
                  ))}
                  {v.extra_specs.length > 0 && (
                    <div className="rounded-[var(--radius-xl)] border border-border bg-surface p-5">
                      <h3 className="font-sans text-sm font-semibold text-accent-text">{t("more")}</h3>
                      <dl className="mt-3 divide-y divide-border text-sm">
                        {v.extra_specs.map((spec) => (
                          <div key={spec.label_en} className="flex justify-between gap-4 py-2.5">
                            <dt className="text-muted-foreground">{ar ? spec.label_ar : spec.label_en}</dt>
                            <dd className="text-end font-medium">{spec.value}</dd>
                          </div>
                        ))}
                      </dl>
                    </div>
                  )}
                </div>
              </Section>

              {featureGroups.length > 0 && (
                <Section title={t("features")}>
                  <div className="grid gap-6 sm:grid-cols-2">
                    {featureGroups.map((group) => (
                      <div key={group.title}>
                        <h3 className="font-sans text-sm font-semibold">{group.title}</h3>
                        <ul className="mt-2 flex flex-wrap gap-2">
                          {group.items.map((item) => (
                            <li key={item} className="rounded-full border border-border bg-surface px-3 py-1 text-sm">
                              {item}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ))}
                  </div>
                </Section>
              )}

              <Section id="doctor-check" title={t("report.title")} lead={t("report.lead")}>
                <DoctorReport report={report} categories={options?.doctor_check ?? []} />
              </Section>
            </div>

            {branch && (
              <div className="lg:col-span-5">
                <BranchCard branch={branch} ar={ar} title={t("branch.title")} hoursLabel={t("branch.today")} closedLabel={t("branch.closedToday")} />
              </div>
            )}
          </div>

          {similar.length > 0 && (
            <Section className="mt-20" title={t("similar")}>
              <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
                {similar.map((car) => (
                  <li key={car.id}>
                    <VehicleCard vehicle={car} labels={labels} branch={branchName.get(car.branch_id)} />
                  </li>
                ))}
              </ul>
            </Section>
          )}
        </div>

        {/* Phones: price and the main action stay in reach while reading. */}
        <div className="fixed inset-x-0 bottom-0 z-30 flex items-center justify-between gap-3 border-t border-border bg-background/90 px-5 py-3 backdrop-blur lg:hidden">
          <p className="whitespace-nowrap font-display text-xl font-semibold" dir={v.list_price ? "ltr" : undefined}>
            {v.list_price ? money(v.list_price) : t("priceOnRequest")}
          </p>
          {/* Jumps to the actions above, which know whether the visitor is signed in. */}
          <a href="#test-drive" className={buttonVariants({ variant: "accent", className: undefined })}>
            {t("testDrive")}
          </a>
        </div>
      </NextIntlClientProvider>
    </main>
  );
}

function Fact({ icon, value, label }: { icon: ReactNode; value: string; label: string }) {
  return (
    <li className="grid justify-items-center gap-1 rounded-[var(--radius-md)] bg-surface-2 px-2 py-3">
      <span className="text-muted-foreground">{icon}</span>
      <span className="font-semibold">{value}</span>
      <span className="text-xs text-muted-foreground">{label}</span>
    </li>
  );
}

function Section({ id, title, lead, className, children }: { id?: string; title: string; lead?: string; className?: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={id ? `${id}-title` : undefined} className={cn("scroll-mt-28", className)}>
      <h2 id={id ? `${id}-title` : undefined} className="text-2xl font-semibold sm:text-3xl">
        {title}
      </h2>
      {lead && <p className="mt-2 text-muted-foreground">{lead}</p>}
      <div className="mt-6">{children}</div>
    </section>
  );
}

function BranchCard({ branch, ar, title, hoursLabel, closedLabel }: { branch: Branch; ar: boolean; title: string; hoursLabel: string; closedLabel: string }) {
  const hours = (branch as Branch & { hours?: { weekday: number; opens: string; closes: string }[] }).hours ?? [];
  // Backend weekdays: 0 = Monday … 6 = Sunday (Python's convention).
  const today = (new Date().getDay() + 6) % 7;
  const open = hours.find((h) => h.weekday === today);
  return (
    <div className="rounded-[var(--radius-xl)] border border-border bg-surface p-6 lg:sticky lg:top-24">
      <h2 className="font-sans text-sm font-semibold text-accent-text">{title}</h2>
      <p className="mt-3 text-xl font-semibold">{ar ? branch.name_ar : branch.name_en}</p>
      <p className="mt-2 flex items-start gap-2 text-sm text-muted-foreground">
        <MapPin aria-hidden className="mt-0.5 size-4 shrink-0" />
        {ar ? branch.address_ar : branch.address_en}
      </p>
      <p className="mt-3 text-sm">
        <span className="text-muted-foreground">{hoursLabel}: </span>
        {open ? (
          <span dir="ltr" className="font-medium">
            {open.opens.slice(0, 5)} – {open.closes.slice(0, 5)}
          </span>
        ) : (
          <span className="font-medium">{closedLabel}</span>
        )}
      </p>
      {branch.phone && (
        <a href={`tel:${branch.phone}`} className={buttonVariants({ variant: "outline", className: "mt-5 w-full " })}>
          <Phone aria-hidden />
          <span dir="ltr">{branch.phone}</span>
        </a>
      )}
    </div>
  );
}

function Unavailable({ title, body, back }: { title: string; body: string; back: string }) {
  return (
    <main id="main" className="grid min-h-dvh place-items-center px-6 text-center">
      <div className="max-w-md">
        <span className="mx-auto mb-4 grid size-12 place-items-center rounded-full bg-surface-2 text-muted-foreground">
          <CloudOff aria-hidden className="size-6" />
        </span>
        <h1 className="text-2xl">{title}</h1>
        <p className="mt-2 text-muted-foreground">{body}</p>
        <Link href="/showroom" className={buttonVariants({ className: "mt-8 " })}>
          {back}
        </Link>
      </div>
    </main>
  );
}

type T = (key: string, values?: Record<string, string | number>) => string;

/** The spec sheet in three groups; empty values are left out, so a short listing stays short. */
function specGroups(v: VehicleDetail, { t, label, num }: { t: unknown; label: (group: string, value?: string | null) => string; num: (n: number) => string }) {
  const tr = t as T;
  const unit = (value: number | string | null | undefined, suffix: string) => (value == null || value === "" ? null : `${typeof value === "number" ? num(value) : value} ${suffix}`);
  const yes = (value: boolean | undefined) => (value == null ? null : value ? tr("yes") : tr("no"));
  const groups: { title: string; rows: [string, string | null | undefined][] }[] = [
    {
      title: tr("groups.engine"),
      rows: [
        [tr("spec.engine"), unit(v.engine_capacity_cc, tr("units.cc"))],
        [tr("spec.cylinders"), v.cylinders != null ? num(v.cylinders) : null],
        [tr("spec.horsepower"), unit(v.horsepower, tr("units.hp"))],
        [tr("spec.torque"), unit(v.torque_nm, tr("units.nm"))],
        [tr("spec.gears"), v.gears != null ? num(v.gears) : null],
        [tr("spec.drivetrain"), label("drivetrains", v.drivetrain)],
        [tr("spec.topSpeed"), unit(v.top_speed_kmh, tr("units.kmh"))],
        [tr("spec.acceleration"), unit(v.acceleration_0_100_s, tr("units.s"))],
        [tr("spec.consumption"), unit(v.fuel_consumption_l_100km, tr("units.l100"))],
        [tr("spec.battery"), unit(v.battery_kwh, tr("units.kwh"))],
        [tr("spec.range"), unit(v.electric_range_km, tr("km"))],
      ],
    },
    {
      title: tr("groups.body"),
      rows: [
        [tr("spec.body"), label("body_types", v.body_type)],
        [tr("spec.doors"), v.doors != null ? num(v.doors) : null],
        [tr("spec.seats"), v.seats != null ? num(v.seats) : null],
        [tr("spec.exterior"), v.exterior_color],
        [tr("spec.interior"), [v.interior_color, label("interior_materials", v.interior_material)].filter(Boolean).join(" · ")],
        [tr("spec.regional"), label("regional_specs", v.regional_spec)],
      ],
    },
    {
      title: tr("groups.history"),
      rows: [
        [tr("spec.condition"), label("conditions", v.condition)],
        [tr("spec.mileage"), unit(v.mileage_km, tr("km"))],
        [tr("spec.owners"), v.previous_owners != null ? num(v.previous_owners) : null],
        [tr("spec.accidents"), label("accident_history", v.accident_history)],
        [tr("spec.paint"), label("paint_condition", v.paint_condition)],
        [tr("spec.service"), yes(v.service_history)],
        [tr("spec.warrantyUntil"), v.warranty_until ?? null],
        [tr("spec.warrantyKm"), unit(v.warranty_km, tr("km"))],
      ],
    },
  ];
  return groups
    .map((group) => ({ ...group, rows: group.rows.filter((row): row is [string, string] => Boolean(row[1])) }))
    .filter((group) => group.rows.length > 0);
}

function groupFeatures(features: VehicleDetail["features"], labels: Labels, ar: boolean) {
  const groups = new Map<string, string[]>();
  for (const feature of features) {
    const list = groups.get(feature.category) ?? [];
    list.push(ar ? feature.name_ar : feature.name_en);
    groups.set(feature.category, list);
  }
  return [...groups].map(([category, items]) => {
    const option = labels.feature_categories?.[category];
    return { title: option ? (ar ? option.ar : option.en) : category, items };
  });
}
