import { notFound } from "next/navigation";
import { hasLocale } from "next-intl";
import { setRequestLocale } from "next-intl/server";

import { type Locale, routing } from "./routing";

export type LocaleParams = { params: Promise<{ locale: string }> };

/** Validates the [locale] segment, enables static rendering for it, and returns the typed locale. */
export async function resolveLocale({ params }: LocaleParams): Promise<Locale> {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  return locale;
}
