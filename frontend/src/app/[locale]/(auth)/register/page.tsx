import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { RegisterForm } from "@/components/auth/register-form";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { asIntent } from "@/lib/auth/claims";
import { first, type Search } from "@/lib/auth/search";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Auth.register" });
  return { title: t("title"), robots: { index: false } };
}

export default async function RegisterPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  await resolveLocale(props);
  const search = await searchParams;
  return <RegisterForm next={first(search.next)} intent={asIntent(first(search.intent))} />;
}
