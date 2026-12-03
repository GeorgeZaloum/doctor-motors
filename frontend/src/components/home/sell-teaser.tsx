import { ArrowUpRight } from "lucide-react";
import { getTranslations } from "next-intl/server";
import type { CSSProperties } from "react";

import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";

import { RiseGroup } from "./rise";

/** Sell your car in three steps (instant estimate → check at the branch → binding offer valid 72 h). */
export async function SellTeaser() {
  const t = await getTranslations("Home.sell");
  const steps = ["estimate", "check", "offer"] as const;
  return (
    <section aria-labelledby="sell-title" className="px-5 py-24 sm:px-8 sm:py-28">
      <div className="relative mx-auto max-w-7xl overflow-hidden rounded-[var(--radius-xl)] bg-dm-graphite-900 px-6 py-14 text-dm-graphite-50 sm:px-12 lg:px-16">
        <div aria-hidden className="sell-glow pointer-events-none absolute inset-0" />
        <div className="relative grid gap-12 lg:grid-cols-[1fr_1.2fr] lg:items-center">
          <div>
            <p className="text-sm font-semibold tracking-wide text-dm-rosso-300">{t("eyebrow")}</p>
            <h2 id="sell-title" className="mt-3 text-4xl font-semibold sm:text-5xl">
              {t("title")}
            </h2>
            <p className="mt-5 max-w-md leading-8 opacity-80">{t("body")}</p>
            <Link href="/sell" className={buttonVariants({ variant: "accent", size: "lg", className: "mt-8 px-8" })}>
              {t("cta")}
              <ArrowUpRight aria-hidden className="rtl:-scale-x-100" />
            </Link>
          </div>
          <RiseGroup as="ul" className="grid gap-4">
            {steps.map((key, index) => (
              <li
                key={key}
                data-rise
                style={{ "--i": index } as CSSProperties}
                className="flex gap-5 rounded-[var(--radius-lg)] border border-current/15 bg-current/[0.04] p-5"
              >
                <span className="font-display text-4xl font-bold leading-none text-dm-rosso-300 tabular">{index + 1}</span>
                <span>
                  <span className="block text-lg font-semibold">{t(`steps.${key}.title`)}</span>
                  <span className="mt-1 block text-sm leading-7 opacity-75">{t(`steps.${key}.body`)}</span>
                </span>
              </li>
            ))}
          </RiseGroup>
        </div>
      </div>
    </section>
  );
}
