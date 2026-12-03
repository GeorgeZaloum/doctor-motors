import { CarFront, KeyRound, Percent, Sparkles } from "lucide-react";
import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";

import { OfferCard } from "@/components/home/offer-card";
import { buttonVariants } from "@/components/ui/button";
import { clientMessages } from "@/i18n/client-messages";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { getCampaigns, getShowcase } from "@/lib/public-api";

export const revalidate = 60;

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Offers" });
  return { title: t("title"), description: t("subtitle") };
}

/** The manager's six home-page offers in full, then every running promotion with its terms. */
export default async function OffersPage(props: LocaleParams) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Offers" });
  const [showcase, campaigns] = await Promise.all([getShowcase(), getCampaigns()]);
  const f = await serverFormat(locale);

  const ruleText = (rule: NonNullable<typeof campaigns>[number]["rules"][number]) => {
    const value = rule.kind === "percent" ? `${Number(rule.value)}%` : f.money(rule.value);
    const parts = [t(`rule.${rule.applies_to}`, { value })];
    if (rule.max_discount) parts.push(t("rule.cap", { amount: f.money(rule.max_discount) }));
    if (rule.min_amount) parts.push(t("rule.min", { amount: f.money(rule.min_amount) }));
    if (rule.min_rental_days) parts.push(t("rule.days", { days: rule.min_rental_days }));
    if (rule.min_year || rule.max_year) parts.push(t("rule.years", { from: rule.min_year ?? "…", to: rule.max_year ?? "…" }));
    return parts.join(" · ");
  };

  return (
    <main id="main" className="min-h-dvh bg-background pb-24">
      <section className="relative overflow-hidden bg-dm-graphite-950 pb-16 pt-32 text-white">
        <p aria-hidden className="pointer-events-none absolute -bottom-10 start-0 select-none font-display text-[22vw] font-bold leading-none text-white/[0.04]">
          {t("wordmark")}
        </p>
        <div aria-hidden className="absolute -start-32 top-10 size-96 rounded-full bg-dm-rosso-600/30 blur-3xl" />
        <div className="relative mx-auto grid max-w-7xl gap-4 px-5 sm:px-8">
          <p className="text-sm font-semibold tracking-[0.2em] text-dm-rosso-300 uppercase">{t("eyebrow")}</p>
          <h1 className="max-w-3xl font-display text-4xl font-semibold leading-tight sm:text-6xl">{t("title")}</h1>
          <p className="max-w-2xl text-lg text-white/75">{t("subtitle")}</p>
        </div>
      </section>

      <div className="mx-auto mt-14 grid max-w-7xl gap-16 px-5 sm:px-8">
        <section aria-labelledby="picked" className="grid gap-6">
          <h2 id="picked" className="flex items-center gap-3 font-display text-3xl font-semibold">
            <Sparkles aria-hidden className="size-6 text-accent-text" />
            {t("picked")}
          </h2>
          {showcase?.length ? (
            <NextIntlClientProvider messages={await clientMessages("Home")}>
              <ul className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
                {showcase.map((entry, index) => (
                  <li key={entry.position} className={index === 0 ? "md:col-span-2 lg:row-span-2" : undefined}>
                    <OfferCard entry={entry} featured={index === 0} priority={index === 0} />
                  </li>
                ))}
              </ul>
            </NextIntlClientProvider>
          ) : (
            <p className="rounded-2xl border border-dashed border-border-strong p-10 text-center text-muted-foreground">{t("noneShowcase")}</p>
          )}
        </section>

        <section aria-labelledby="running" className="grid gap-6">
          <h2 id="running" className="flex items-center gap-3 font-display text-3xl font-semibold">
            <Percent aria-hidden className="size-6 text-accent-text" />
            {t("running")}
          </h2>
          {campaigns?.length ? (
            <ul className="grid gap-4 md:grid-cols-2">
              {campaigns.map((campaign) => {
                const sale = campaign.rules.some((r) => r.applies_to !== "rental");
                const rental = campaign.rules.some((r) => r.applies_to !== "sale");
                return (
                  <li key={campaign.id} className="grid gap-4 rounded-2xl border border-border bg-surface p-6 shadow-sm">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <h3 className="text-xl font-semibold">{ar ? campaign.name_ar : campaign.name_en}</h3>
                      <span className="rounded-full bg-accent/12 px-3 py-1 text-xs font-semibold text-accent-text">
                        {t("until", { date: f.date(campaign.ends_at) })}
                      </span>
                    </div>
                    {(ar ? campaign.description_ar : campaign.description_en) ? (
                      <p className="text-muted-foreground">{ar ? campaign.description_ar : campaign.description_en}</p>
                    ) : null}
                    <ul className="grid gap-1.5 text-sm">
                      {campaign.rules.map((rule) => (
                        <li key={rule.id} className="flex gap-2">
                          <Percent aria-hidden className="mt-0.5 size-4 shrink-0 text-accent-text" />
                          {ruleText(rule)}
                        </li>
                      ))}
                    </ul>
                    <div className="flex flex-wrap gap-2">
                      {sale ? (
                        <Link href="/showroom" className={buttonVariants({ variant: "outline", size: "sm", className: undefined })}>
                          <CarFront aria-hidden />
                          {t("toShowroom")}
                        </Link>
                      ) : null}
                      {rental ? (
                        <Link href="/rent" className={buttonVariants({ variant: "outline", size: "sm", className: undefined })}>
                          <KeyRound aria-hidden />
                          {t("toRent")}
                        </Link>
                      ) : null}
                    </div>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="rounded-2xl border border-dashed border-border-strong p-10 text-center text-muted-foreground">{t("noneRunning")}</p>
          )}
          <p className="text-sm text-muted-foreground">{t("note")}</p>
        </section>
      </div>
    </main>
  );
}
