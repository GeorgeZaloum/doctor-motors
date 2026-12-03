import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { VerifyEmail } from "@/components/auth/link-forms";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { first, type Search } from "@/lib/auth/search";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Auth.verify" });
  return { title: t("title"), robots: { index: false }, referrer: "no-referrer" };
}

export default async function VerifyEmailPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  await resolveLocale(props);
  return <VerifyEmail token={first((await searchParams).token, 128)} />;
}
