import { BadgeDollarSign, CalendarCheck, ClipboardCheck, Handshake, Repeat } from "lucide-react";
import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";

import { EstimateForm } from "@/components/sell/sell-forms";
import { buttonVariants } from "@/components/ui/button";
import { clientMessages } from "@/i18n/client-messages";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { ACQUISITION_OFFER_HOURS } from "@/lib/business";
import { getMakes, getOptions } from "@/lib/public-api";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Sell" });
  return { title: t("title"), description: t("subtitle") };
}

/** Sell your car or trade it in: instant estimate, then a binding offer after a Doctor Check at a branch. */
export default async function SellPage(props: LocaleParams) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Sell" });
  const [makes, options] = await Promise.all([getMakes(), getOptions()]);
  const steps = [
    { icon: BadgeDollarSign, title: t("steps.estimate.title"), body: t("steps.estimate.body") },
    { icon: ClipboardCheck, title: t("steps.check.title"), body: t("steps.check.body") },
    { icon: Handshake, title: t("steps.offer.title"), body: t("steps.offer.body", { hours: ACQUISITION_OFFER_HOURS }) },
  ];

  return (
    <main id="main" className="min-h-dvh bg-background pb-24">
      <NextIntlClientProvider messages={await clientMessages("Sell", "Errors")}>
        <section className="relative overflow-hidden bg-dm-graphite-950 pb-20 pt-32 text-white">
          <div aria-hidden className="absolute -end-40 -top-40 size-[36rem] rounded-full bg-dm-rosso-600/30 blur-3xl" />
          <div className="relative mx-auto grid max-w-7xl gap-10 px-5 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:items-start">
            <div className="grid gap-5 lg:pt-8">
              <p className="text-sm font-semibold tracking-[0.2em] text-dm-rosso-300 uppercase">{t("eyebrow")}</p>
              <h1 className="font-display text-4xl font-semibold leading-tight sm:text-6xl">{t("title")}</h1>
              <p className="max-w-lg text-lg text-white/75">{t("subtitle")}</p>
              <ol className="mt-4 grid gap-5">
                {steps.map(({ icon: Icon, title, body }, index) => (
                  <li key={title} className="flex gap-4">
                    <span className="grid size-11 shrink-0 place-items-center rounded-full border border-white/15 bg-white/8">
                      <Icon aria-hidden className="size-5 text-dm-rosso-300" />
                    </span>
                    <span className="grid gap-1">
                      <span className="font-semibold">
                        {index + 1}. {title}
                      </span>
                      <span className="text-sm text-white/70">{body}</span>
                    </span>
                  </li>
                ))}
              </ol>
            </div>
            <div className="rounded-[var(--radius-xl)] bg-background p-5 text-foreground shadow-2xl sm:p-8">
              <h2 className="mb-1 font-display text-2xl font-semibold">{t("estimate.title")}</h2>
              <p className="mb-6 text-sm text-muted-foreground">{t("estimate.subtitle")}</p>
              <EstimateForm
                makes={(makes ?? []).filter((m) => m.is_active !== false).map((m) => ({ id: m.id, name: ar ? m.name_ar : m.name_en }))}
                accidents={(options?.accident_history ?? []).map((o) => ({ value: o.value, label: ar ? o.ar : o.en }))}
              />
            </div>
          </div>
        </section>

        <section className="mx-auto mt-16 grid max-w-7xl gap-6 px-5 sm:px-8 md:grid-cols-2">
          <div className="grid gap-3 rounded-2xl border border-border bg-surface p-6">
            <Repeat aria-hidden className="size-6 text-accent-text" />
            <h2 className="font-display text-2xl font-semibold">{t("tradeIn.title")}</h2>
            <p className="text-muted-foreground">{t("tradeIn.body")}</p>
            <Link href="/sell/request?purpose=trade_in" className={buttonVariants({ variant: "outline", className: "w-fit " })}>
              {t("tradeIn.cta")}
            </Link>
          </div>
          <div className="grid gap-3 rounded-2xl border border-border bg-surface p-6">
            <CalendarCheck aria-hidden className="size-6 text-accent-text" />
            <h2 className="font-display text-2xl font-semibold">{t("direct.title")}</h2>
            <p className="text-muted-foreground">{t("direct.body")}</p>
            <Link href="/sell/request" className={buttonVariants({ variant: "accent", className: "w-fit " })}>
              {t("direct.cta")}
            </Link>
          </div>
        </section>
      </NextIntlClientProvider>
    </main>
  );
}
