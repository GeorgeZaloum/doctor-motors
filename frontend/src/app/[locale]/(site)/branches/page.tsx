import { CarFront, Clock, KeyRound, Mail, MapPin, Navigation, Phone } from "lucide-react";
import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getFormatter, getTranslations } from "next-intl/server";

import { ContactForm } from "@/components/site/contact-form";
import { buttonVariants } from "@/components/ui/button";
import { clientMessages } from "@/i18n/client-messages";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { getBranches } from "@/lib/public-api";

export const revalidate = 300;

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Branches" });
  return { title: t("title"), description: t("subtitle") };
}

// Python weekdays (0 = Monday) shown from Saturday, the local week's first day.
const WEEK = [5, 6, 0, 1, 2, 3, 4];

/** Every branch: address, phone, services, the week's hours, directions; then a contact form. */
export default async function BranchesPage(props: LocaleParams) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Branches" });
  const format = await getFormatter({ locale });
  const branches = ((await getBranches()) ?? []).filter((b) => b.is_active !== false);
  // 2024-01-01 was a Monday: weekday n is that date + n days.
  const dayName = (weekday: number) =>
    format.dateTime(new Date(Date.UTC(2024, 0, 1 + weekday, 12)), { weekday: "long", timeZone: "UTC" });
  const time = (value: string) => value.slice(0, 5);

  return (
    <main id="main" className="min-h-dvh bg-background pb-24">
      <section className="bg-dm-graphite-950 pb-14 pt-32 text-white">
        <div className="mx-auto grid max-w-7xl gap-4 px-5 sm:px-8">
          <p className="text-sm font-semibold tracking-[0.2em] text-dm-rosso-300 uppercase">{t("eyebrow")}</p>
          <h1 className="font-display text-4xl font-semibold leading-tight sm:text-6xl">{t("title")}</h1>
          <p className="max-w-2xl text-lg text-white/75">{t("subtitle")}</p>
        </div>
      </section>

      <div className="mx-auto mt-12 grid max-w-7xl gap-14 px-5 sm:px-8">
        {branches.length ? (
          <ul className="grid gap-6 lg:grid-cols-3">
            {branches.map((branch) => {
              const map =
                branch.latitude && branch.longitude
                  ? `https://www.google.com/maps/search/?api=1&query=${branch.latitude},${branch.longitude}`
                  : `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${branch.address_en}, ${branch.city_en}`)}`;
              return (
                <li key={branch.id} className="grid content-start gap-5 rounded-[var(--radius-xl)] border border-border bg-surface p-6 shadow-sm">
                  <div className="grid gap-1">
                    <p className="text-sm text-accent-text">{ar ? branch.city_ar : branch.city_en}</p>
                    <h2 className="font-display text-2xl font-semibold">{ar ? branch.name_ar : branch.name_en}</h2>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {branch.offers_sales !== false ? (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-surface-2 px-3 py-1 text-xs font-medium">
                        <CarFront aria-hidden className="size-3.5" />
                        {t("sales")}
                      </span>
                    ) : null}
                    {branch.offers_rentals !== false ? (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-surface-2 px-3 py-1 text-xs font-medium">
                        <KeyRound aria-hidden className="size-3.5" />
                        {t("rentals")}
                      </span>
                    ) : null}
                  </div>
                  <ul className="grid gap-2 text-sm">
                    <li className="flex gap-2">
                      <MapPin aria-hidden className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                      {ar ? branch.address_ar : branch.address_en}
                    </li>
                    {branch.phone ? (
                      <li className="flex gap-2">
                        <Phone aria-hidden className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                        <a href={`tel:${branch.phone}`} dir="ltr" className="inline-flex min-h-10 items-center hover:text-accent-text hover:underline">
                          {branch.phone}
                        </a>
                      </li>
                    ) : null}
                    {branch.email ? (
                      <li className="flex gap-2">
                        <Mail aria-hidden className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                        <a href={`mailto:${branch.email}`} dir="ltr" className="inline-flex min-h-10 items-center hover:text-accent-text hover:underline">
                          {branch.email}
                        </a>
                      </li>
                    ) : null}
                  </ul>
                  <div className="grid gap-2">
                    <p className="flex items-center gap-2 text-sm font-semibold">
                      <Clock aria-hidden className="size-4 text-muted-foreground" />
                      {t("hours")}
                    </p>
                    <table className="w-full text-sm">
                      <tbody className="divide-y divide-border">
                        {WEEK.map((weekday) => {
                          const row = branch.hours.find((h) => h.weekday === weekday);
                          return (
                            <tr key={weekday}>
                              <th scope="row" className="py-1.5 text-start font-normal text-muted-foreground">
                                {dayName(weekday)}
                              </th>
                              <td className="py-1.5 text-end tabular-nums" dir={row ? "ltr" : undefined}>
                                {row ? `${time(row.opens)} – ${time(row.closes)}` : t("closed")}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <a href={map} target="_blank" rel="noopener noreferrer" className={buttonVariants({ variant: "outline", className: "w-fit " })}>
                    <Navigation aria-hidden />
                    {t("directions")}
                  </a>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="rounded-2xl border border-dashed border-border-strong p-10 text-center text-muted-foreground">{t("down")}</p>
        )}

        <section aria-labelledby="contact" className="grid gap-6 rounded-[var(--radius-xl)] border border-border bg-surface p-6 sm:p-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
          <div className="grid content-start gap-3">
            <h2 id="contact" className="font-display text-3xl font-semibold">
              {t("contact.title")}
            </h2>
            <p className="text-muted-foreground">{t("contact.subtitle")}</p>
          </div>
          <NextIntlClientProvider messages={await clientMessages("Branches", "Auth", "Errors")}>
            <ContactForm branches={branches.map((b) => ({ id: b.id, name: ar ? b.name_ar : b.name_en }))} />
          </NextIntlClientProvider>
        </section>
      </div>
    </main>
  );
}
