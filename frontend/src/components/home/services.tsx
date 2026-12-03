import { ArrowUpRight, BadgeDollarSign, CarFront, KeyRound, Repeat } from "lucide-react";
import { getTranslations } from "next-intl/server";
import type { CSSProperties } from "react";

import { Link } from "@/i18n/navigation";

import { RiseGroup } from "./rise";

const SERVICES = [
  { key: "buy", href: "/showroom", Icon: CarFront },
  { key: "rent", href: "/rent", Icon: KeyRound },
  { key: "sell", href: "/sell", Icon: BadgeDollarSign },
  { key: "trade", href: "/sell?trade_in=1", Icon: Repeat },
] as const;

/** The four things a visitor comes for, each a card that leads to its part of the site. */
export async function Services() {
  const t = await getTranslations("Home.services");
  return (
    <section aria-labelledby="services-title" className="bg-surface-2 py-24 sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="max-w-2xl">
          <p className="text-sm font-semibold tracking-wide text-accent-text">{t("eyebrow")}</p>
          <h2 id="services-title" className="mt-3 text-4xl font-semibold sm:text-5xl">
            {t("title")}
          </h2>
        </div>
        <RiseGroup as="ul" className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {SERVICES.map(({ key, href, Icon }, index) => (
            <li key={key} data-rise style={{ "--i": index } as CSSProperties}>
              <Link
                href={href}
                className="group flex h-full flex-col rounded-[var(--radius-xl)] border border-border bg-surface p-6 shadow-sm transition-[border-color,box-shadow,transform] duration-300 hover:-translate-y-1 hover:border-border-strong hover:shadow-lg"
              >
                <span className="grid size-12 place-items-center rounded-2xl bg-accent/10 text-accent-text transition-colors group-hover:bg-accent group-hover:text-on-accent">
                  <Icon aria-hidden className="size-6" />
                </span>
                <h3 className="mt-6 text-xl font-semibold">{t(`${key}.title`)}</h3>
                <p className="mt-2 flex-1 text-sm leading-7 text-muted-foreground">{t(`${key}.body`)}</p>
                <span className="mt-6 inline-flex items-center gap-1.5 text-sm font-semibold text-accent-text">
                  {t(`${key}.cta`)}
                  <ArrowUpRight aria-hidden className="size-4 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 rtl:-scale-x-100" />
                </span>
              </Link>
            </li>
          ))}
        </RiseGroup>
      </div>
    </section>
  );
}
