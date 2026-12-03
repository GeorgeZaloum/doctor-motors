import { CalendarCheck, KeyRound, Route } from "lucide-react";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";
import type { ReactNode } from "react";

import { BrandLogo } from "@/components/site/brand-mark";
import { LocaleSwitch, ThemeToggle } from "@/components/site/switches";
import { clientMessages } from "@/i18n/client-messages";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";

/**
 * Sign-in, sign-up and the emailed-link steps. A quiet split screen: the form on the reading side, the
 * night road from the landing page on the other, so the account feels part of the same showroom.
 */
export default async function AuthLayout({ children, ...props }: LocaleParams & { children: ReactNode }) {
  const locale = await resolveLocale(props);
  const t = await getTranslations({ locale, namespace: "Auth.panel" });
  const meta = await getTranslations({ locale, namespace: "Meta" });
  const points = [
    { icon: KeyRound, text: t("points.reserve") },
    { icon: CalendarCheck, text: t("points.drive") },
    { icon: Route, text: t("points.track") },
  ];

  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
      <div className="flex flex-col px-5 py-5 sm:px-10">
        <header className="flex items-center justify-between gap-4">
          <Link href="/" className="rounded-md" aria-label={meta("appName")}>
            <BrandLogo name={meta("appName")} />
          </Link>
          <div className="flex items-center gap-1">
            <LocaleSwitch />
            <ThemeToggle />
          </div>
        </header>
        <main id="main" className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center py-12">
          <NextIntlClientProvider messages={await clientMessages("Auth")}>{children}</NextIntlClientProvider>
        </main>
      </div>

      <aside aria-hidden className="relative hidden overflow-hidden bg-dm-graphite-950 lg:block">
        <div
          className="auth-scene absolute inset-0 bg-cover bg-center"
          style={{ backgroundImage: "url(/scenes/night-road.jpg)" }}
        />
        <div className="absolute inset-0 bg-linear-to-t from-dm-graphite-950 via-dm-graphite-950/55 to-dm-graphite-950/10" />
        <div className="absolute inset-x-0 bottom-0 grid gap-6 p-12 text-white xl:p-16">
          <p className="text-sm font-semibold tracking-[0.2em] text-dm-rosso-300 uppercase">{t("eyebrow")}</p>
          <h2 className="max-w-lg font-display text-5xl leading-tight font-semibold">{t("title")}</h2>
          <p className="max-w-md text-lg text-white/75">{t("body")}</p>
          <ul className="grid gap-3 pt-2">
            {points.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-white/90">
                <span className="grid size-9 place-items-center rounded-full border border-white/15 bg-white/8 backdrop-blur">
                  <Icon className="size-4 text-dm-rosso-300" />
                </span>
                {text}
              </li>
            ))}
          </ul>
        </div>
      </aside>
    </div>
  );
}
