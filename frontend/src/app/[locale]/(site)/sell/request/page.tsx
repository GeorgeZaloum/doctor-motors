import { ArrowLeft } from "lucide-react";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";

import { RequestForm } from "@/components/sell/sell-forms";
import { clientMessages } from "@/i18n/client-messages";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { first, type Search } from "@/lib/auth/search";
import { getSession } from "@/lib/auth/session";
import { getBranches, getMakes, getOptions } from "@/lib/public-api";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Sell.request" });
  return { title: t("title"), robots: { index: false } };
}

const KEYS = ["make", "model", "year", "mileage", "condition", "accident", "purpose"] as const;

/** The full sell / trade-in request. Signed-out visitors sign in first and come back with their answers. */
export default async function SellRequestPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Sell.request" });
  const raw = await searchParams;
  // Only short alphanumeric values are carried over from the estimate.
  const initial = Object.fromEntries(
    KEYS.map((key) => [key, first(raw[key], 24)]).filter((pair): pair is [string, string] => Boolean(pair[1] && /^[\w-]+$/.test(pair[1]))),
  );
  if (!(await getSession())) {
    const here = `/sell/request${Object.keys(initial).length ? `?${new URLSearchParams(initial)}` : ""}`;
    redirect(`/${locale}/login?next=${encodeURIComponent(here)}`);
  }

  const [makes, options, branches] = await Promise.all([getMakes(), getOptions(), getBranches()]);
  const opt = (list: { value: string; ar: string; en: string }[] | undefined) => (list ?? []).map((o) => ({ value: o.value, label: ar ? o.ar : o.en }));

  return (
    <main id="main" className="min-h-dvh bg-background pb-24 pt-28">
      <NextIntlClientProvider messages={await clientMessages("Sell", "Errors")}>
        <div className="mx-auto grid max-w-4xl gap-8 px-5 sm:px-8">
          <Link href="/sell" className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
            <ArrowLeft aria-hidden className="size-4 rtl:-scale-x-100" />
            {t("back")}
          </Link>
          <header className="grid gap-3">
            <h1 className="font-display text-4xl font-semibold sm:text-5xl">{t("title")}</h1>
            <p className="max-w-2xl text-muted-foreground">{t("subtitle")}</p>
          </header>
          <RequestForm
            makes={(makes ?? []).filter((m) => m.is_active !== false).map((m) => ({ id: m.id, name: ar ? m.name_ar : m.name_en }))}
            branches={(branches ?? []).filter((b) => b.offers_sales !== false && b.is_active !== false).map((b) => ({ value: String(b.id), label: ar ? b.name_ar : b.name_en }))}
            fuels={opt(options?.fuel_types)}
            gearboxes={opt(options?.transmissions)}
            accidents={opt(options?.accident_history)}
            specs={opt(options?.regional_specs)}
            initial={initial}
          />
        </div>
      </NextIntlClientProvider>
    </main>
  );
}
