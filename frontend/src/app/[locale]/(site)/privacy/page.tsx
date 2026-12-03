import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { LegalPage } from "@/components/site/legal-page";
import { type LocaleParams, resolveLocale } from "@/i18n/params";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Legal.privacy" });
  return { title: t("title") };
}

export default async function Page(props: LocaleParams) {
  return <LegalPage locale={await resolveLocale(props)} page="privacy" />;
}
