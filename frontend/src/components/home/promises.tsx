import { FileCheck2, Handshake, ReceiptText, ShieldCheck } from "lucide-react";
import { getTranslations } from "next-intl/server";
import type { CSSProperties } from "react";

import { RiseGroup } from "./rise";

const PROMISES = [
  { key: "inspected", Icon: ShieldCheck },
  { key: "verifiable", Icon: FileCheck2 },
  { key: "transparent", Icon: ReceiptText },
  { key: "binding", Icon: Handshake },
] as const;

/**
 * What the company commits to - every line backed by something the system really does (Doctor Check, the
 * verifiable report code, itemised invoices, the 72-hour binding purchase offer). Deliberately not customer
 * testimonials: there are none yet, and invented ones would mislead visitors.
 */
export async function Promises() {
  const t = await getTranslations("Home.promises");
  return (
    <section aria-labelledby="promises-title" className="py-24 sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-sm font-semibold tracking-wide text-accent-text">{t("eyebrow")}</p>
          <h2 id="promises-title" className="mt-3 text-4xl font-semibold sm:text-5xl">
            {t("title")}
          </h2>
        </div>
        <RiseGroup as="ul" className="mt-14 grid gap-x-10 gap-y-12 sm:grid-cols-2 lg:grid-cols-4">
          {PROMISES.map(({ key, Icon }, index) => (
            <li key={key} data-rise style={{ "--i": index } as CSSProperties} className="text-center">
              <span className="mx-auto grid size-14 place-items-center rounded-full border border-border bg-surface text-accent-text shadow-sm">
                <Icon aria-hidden className="size-6" />
              </span>
              <h3 className="mt-5 text-lg font-semibold">{t(`${key}.title`)}</h3>
              <p className="mt-2 text-sm leading-7 text-muted-foreground">{t(`${key}.body`)}</p>
            </li>
          ))}
        </RiseGroup>
      </div>
    </section>
  );
}
