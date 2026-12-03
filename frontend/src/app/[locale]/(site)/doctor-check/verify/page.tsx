import { BadgeCheck, CloudOff, SearchX, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { DoctorReport } from "@/components/showroom/doctor-report";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { first, type Search } from "@/lib/auth/search";
import { getOptions, verifyReport } from "@/lib/public-api";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Verify" });
  return { title: t("title"), description: t("subtitle") };
}

/**
 * Anyone holding a Doctor Check certificate (a buyer, a bank, an insurer) checks it here by its code and
 * sees the report as published — the proof that the paper in their hand is genuine.
 */
export default async function VerifyPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Verify" });
  const raw = first((await searchParams).code, 64)?.trim() ?? "";
  const code = /^[A-Za-z0-9-]{4,64}$/.test(raw) ? raw.toUpperCase() : null;
  const [found, options] = await Promise.all([code ? verifyReport(code) : null, code ? getOptions() : null]);
  const f = await serverFormat(locale);

  return (
    <main id="main" className="min-h-dvh bg-background pb-24">
      <section className="bg-dm-graphite-950 pb-14 pt-32 text-white">
        <div className="mx-auto grid max-w-3xl gap-5 px-5 text-center sm:px-8">
          <span className="mx-auto grid size-16 place-items-center rounded-2xl bg-white/8">
            <ShieldCheck aria-hidden className="size-8 text-dm-rosso-300" />
          </span>
          <h1 className="font-display text-4xl font-semibold sm:text-5xl">{t("title")}</h1>
          <p className="text-lg text-white/75">{t("subtitle")}</p>
          <form method="get" className="mx-auto flex w-full max-w-lg flex-wrap gap-3 text-foreground">
            <label htmlFor="code" className="sr-only">
              {t("label")}
            </label>
            <Input
              id="code"
              name="code"
              defaultValue={raw}
              required
              maxLength={64}
              placeholder={t("placeholder")}
              dir="ltr"
              autoComplete="off"
              className="h-12 min-w-0 flex-1 text-center font-mono uppercase tracking-widest"
            />
            <Button type="submit" variant="accent" size="lg" >
              {t("submit")}
            </Button>
          </form>
        </div>
      </section>

      <div className="mx-auto mt-12 grid max-w-4xl gap-8 px-5 sm:px-8">
        {raw && !code ? <Notice icon={SearchX} text={t("malformed")} /> : null}
        {found?.state === "missing" ? <Notice icon={SearchX} text={t("missing")} /> : null}
        {found?.state === "down" ? <Notice icon={CloudOff} text={t("down")} /> : null}
        {found?.state === "ok" ? (
          <>
            <section className="grid gap-4 rounded-[var(--radius-xl)] border border-success/30 bg-success/8 p-6">
              <p className="flex items-center gap-2 font-semibold text-success">
                <BadgeCheck aria-hidden className="size-5" />
                {t("genuine", { code: code ?? "" })}
              </p>
              <h2 className="font-display text-3xl font-semibold">
                {ar ? `${found.report.make_ar} ${found.report.model_ar}` : `${found.report.make} ${found.report.model}`} {found.report.year}
              </h2>
              <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
                <div>
                  <dt className="text-muted-foreground">{t("vin")}</dt>
                  <dd className="font-mono" dir="ltr">…{found.report.vin_tail}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">{t("odometer")}</dt>
                  <dd dir="ltr">{f.number(found.report.odometer_km)} km</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">{t("score")}</dt>
                  <dd>
                    {found.report.score ?? "—"} {found.report.grade ? `· ${found.report.grade}` : ""}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">{t("date")}</dt>
                  <dd>{found.report.completed_at ? f.date(found.report.completed_at) : "—"}</dd>
                </div>
              </dl>
            </section>
            <DoctorReport report={found.report} categories={options?.doctor_check ?? []} />
          </>
        ) : null}
        {!raw ? <p className="text-center text-muted-foreground">{t("hint")}</p> : null}
      </div>
    </main>
  );
}

function Notice({ icon: Icon, text }: { icon: typeof SearchX; text: string }) {
  return (
    <div role="status" className="flex items-start gap-3 rounded-2xl border border-border bg-surface p-6">
      <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-muted-foreground" />
      <p>{text}</p>
    </div>
  );
}
