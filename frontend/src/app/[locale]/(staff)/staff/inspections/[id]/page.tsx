import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LoadError, PageHeader } from "@/components/account/bits";
import { type CheckCategory, InspectionEditor } from "@/components/staff/inspection-editor";
import { BackLink, Details, Panel } from "@/components/staff/table";
import { Link } from "@/i18n/navigation";
import type { LocaleParams } from "@/i18n/params";
import { getOptions } from "@/lib/public-api";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { carNames, staffGetOr404 } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "insp.title");

interface Report {
  id: number;
  vehicle_id: number;
  status: string;
  odometer_km: number;
  score: number | null;
  grade: string | null;
  certified: boolean;
  critical_failures: string[];
  summary_ar: string;
  summary_en: string;
  verify_code: string;
  completed_at: string | null;
  created_at: string;
  items: { code: string; result: string; note: string; photo_url: string | null }[];
}

interface RawCategory {
  code: string;
  ar: string;
  en: string;
  weight: number;
  items: { code: string; ar: string; en: string; critical: boolean }[];
}

/** One Doctor Check report: fill the 91 items, add photos, complete it (score, grade and verify code). */
export default async function InspectionPage(props: { params: Promise<{ locale: string; id: string }> }) {
  const id = Number((await props.params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  const { t, f, ar, pill, may } = await staffPage(props, `/staff/inspections/${id}`, "inspections");
  const report = await staffGetOr404<Report>(`catalog/inspections/${id}/`);
  if (!report) return <LoadError>{t("kit.loadError")}</LoadError>;
  const [options, cars] = await Promise.all([getOptions(), carNames([report.vehicle_id], ar)]);
  const raw = ((options as unknown as { doctor_check?: RawCategory[] } | null)?.doctor_check ?? []) as RawCategory[];
  const categories: CheckCategory[] = raw.map((c) => ({
    code: c.code,
    label: ar ? c.ar : c.en,
    weight: c.weight,
    items: c.items.map((i) => ({ code: i.code, label: ar ? i.ar : i.en, critical: i.critical })),
  }));
  const itemName = new Map(raw.flatMap((c) => c.items).map((i) => [i.code, ar ? i.ar : i.en]));
  const car = cars.get(report.vehicle_id);
  const open = report.status === "in_progress";

  return (
    <div className="grid gap-6">
      <BackLink href="/staff/inspections">{t("insp.title")}</BackLink>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-3">
            {t("insp.report", { id: report.id })} {pill("inspection", report.status)}
          </span>
        }
        subtitle={car ? `${car.title} · ${car.stock}` : undefined}
      />
      <Panel>
        <Details
          items={[
            {
              label: t("kit.car"),
              value: (
                <Link href={`/staff/cars/${report.vehicle_id}`} className="underline-offset-4 hover:underline">
                  {car?.title ?? `#${report.vehicle_id}`}
                </Link>
              ),
            },
            { label: t("car.f.mileage"), value: <span dir="ltr">{f.number(report.odometer_km)} km</span> },
            { label: t("insp.started"), value: f.dateTime(report.created_at) },
            { label: t("insp.score"), value: report.score != null ? `${report.score} / 100 · ${report.grade}` : "—" },
            { label: t("insp.certified"), value: report.status === "completed" ? (report.certified ? t("kit.yes") : t("kit.no")) : "—" },
            { label: t("insp.code"), value: report.verify_code ? <span dir="ltr">{report.verify_code}</span> : "—" },
          ]}
        />
        {report.critical_failures.length ? (
          <p role="alert" className="rounded-lg bg-destructive/10 px-4 py-2 text-sm text-destructive">
            {t("insp.criticalFailed")}: {report.critical_failures.map((code) => itemName.get(code) ?? code).join(" · ")}
          </p>
        ) : null}
        {!open && (report.summary_ar || report.summary_en) ? <p className="text-sm text-muted-foreground">{ar ? report.summary_ar : report.summary_en}</p> : null}
      </Panel>
      <InspectionEditor reportId={report.id} categories={categories} entries={report.items} editable={open && may("inspect")} />
    </div>
  );
}
