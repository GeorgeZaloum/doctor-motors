import { AlertTriangle, BadgeCheck, CheckCircle2, ChevronDown, MinusCircle, XCircle } from "lucide-react";
import { getFormatter, getLocale, getTranslations } from "next-intl/server";

import type { CheckCategory, DoctorReport as Report } from "@/lib/public-api";
import { cn } from "@/lib/utils";

interface CheckItem {
  code: string;
  ar: string;
  en: string;
  critical?: boolean;
}

const RESULT = {
  pass: { Icon: CheckCircle2, className: "text-success" },
  attention: { Icon: AlertTriangle, className: "text-amber-600 dark:text-amber-400" },
  fail: { Icon: XCircle, className: "text-destructive" },
  na: { Icon: MinusCircle, className: "text-muted-foreground" },
} as const;
type Result = keyof typeof RESULT;

/**
 * The car's published Doctor Check: score ring and grade, the inspector's summary, then the 91 points grouped
 * by category (categories with a finding open by themselves). Without a published report, a short note.
 */
export async function DoctorReport({ report, categories }: { report: Report | null; categories: CheckCategory[] }) {
  const t = await getTranslations("Car.report");
  const ar = (await getLocale()) === "ar";
  const format = await getFormatter();

  if (!report) {
    return (
      <div className="rounded-[var(--radius-xl)] border border-dashed border-border-strong bg-surface p-8 text-center">
        <p className="font-semibold">{t("noneTitle")}</p>
        <p className="mt-2 text-sm text-muted-foreground">{t("noneBody")}</p>
      </div>
    );
  }

  const results = new Map(report.items.map((item) => [item.code, item]));
  const counts = { pass: 0, attention: 0, fail: 0 };
  for (const item of report.items) if (item.result in counts) counts[item.result as keyof typeof counts]++;

  return (
    <div className="overflow-hidden rounded-[var(--radius-xl)] border border-border bg-surface">
      <div className="grid gap-6 border-b border-border p-6 sm:grid-cols-[auto_1fr] sm:items-center sm:p-8">
        <ScoreRing score={report.score ?? 0} grade={report.grade ?? ""} label={t("score")} />
        <div>
          <div className="flex flex-wrap items-center gap-2">
            {report.certified && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-success/15 px-3 py-1 text-sm font-semibold text-success">
                <BadgeCheck aria-hidden className="size-4" />
                {t("certified")}
              </span>
            )}
            {report.completed_at && (
              <span className="text-sm text-muted-foreground">
                {t("inspectedOn", { date: format.dateTime(new Date(report.completed_at), { dateStyle: "long" }) })}
              </span>
            )}
          </div>
          <p className="mt-3 text-lg">{ar ? report.summary_ar : report.summary_en}</p>
          <dl className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm">
            <Count label={t("passed")} value={counts.pass} className="text-success" />
            <Count label={t("attention")} value={counts.attention} className="text-amber-600 dark:text-amber-400" />
            <Count label={t("failed")} value={counts.fail} className="text-destructive" />
            {report.odometer_km != null && <Count label={t("odometer")} value={`${format.number(report.odometer_km)} ${t("km")}`} />}
          </dl>
        </div>
      </div>

      <ul className="divide-y divide-border">
        {categories.map((category) => {
          const items = (category.items as CheckItem[]).filter((item) => results.has(item.code));
          if (items.length === 0) return null;
          const issues = items.filter((item) => {
            const result = results.get(item.code)?.result;
            return result === "attention" || result === "fail";
          }).length;
          return (
            <li key={category.code}>
              <details open={issues > 0} className="group">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-6 py-4 transition-colors hover:bg-surface-2 sm:px-8 [&::-webkit-details-marker]:hidden">
                  <span className="font-medium">{ar ? category.ar : category.en}</span>
                  <span className="flex items-center gap-3 text-sm text-muted-foreground">
                    {issues > 0 ? (
                      <span className="text-amber-700 dark:text-amber-400">{t("issues", { count: issues })}</span>
                    ) : (
                      <span className="text-success">{t("allClear", { count: items.length })}</span>
                    )}
                    <ChevronDown aria-hidden className="size-4 transition-transform group-open:rotate-180" />
                  </span>
                </summary>
                <ul className="grid gap-2 px-6 pb-5 sm:grid-cols-2 sm:px-8">
                  {items.map((item) => {
                    const found = results.get(item.code)!;
                    const { Icon, className } = RESULT[(found.result as Result) ?? "na"] ?? RESULT.na;
                    return (
                      <li key={item.code} className="flex items-start gap-2.5 text-sm">
                        <Icon aria-hidden className={cn("mt-0.5 size-4 shrink-0", className)} />
                        <span>
                          {ar ? item.ar : item.en}
                          <span className="sr-only"> — {t(`result.${found.result}`)}</span>
                          {found.note && <span className="block text-xs text-muted-foreground">{found.note}</span>}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </details>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Count({ label, value, className }: { label: string; value: number | string; className?: string }) {
  return (
    <div className="flex items-baseline gap-1.5">
      <dd className={cn("font-semibold", className)}>{value}</dd>
      <dt className="text-muted-foreground">{label}</dt>
    </div>
  );
}

/** The score as a ring (0-100) with the grade in the middle. */
function ScoreRing({ score, grade, label }: { score: number; grade: string; label: string }) {
  const radius = 44;
  const length = 2 * Math.PI * radius;
  return (
    <div className="relative size-32" role="img" aria-label={`${label}: ${score}/100 (${grade})`}>
      <svg viewBox="0 0 100 100" className="size-full -rotate-90">
        <circle cx="50" cy="50" r={radius} fill="none" strokeWidth="8" className="stroke-surface-2" />
        <circle
          cx="50"
          cy="50"
          r={radius}
          fill="none"
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={length}
          strokeDashoffset={length * (1 - Math.min(100, Math.max(0, score)) / 100)}
          className={score >= 90 ? "stroke-success" : score >= 75 ? "stroke-amber-500" : "stroke-destructive"}
        />
      </svg>
      <div aria-hidden className="absolute inset-0 grid place-items-center text-center">
        <div>
          <p className="font-display text-4xl font-semibold leading-none">{grade}</p>
          <p className="mt-1 text-xs text-muted-foreground">{score}/100</p>
        </div>
      </div>
    </div>
  );
}
