import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { ForgotPasswordForm } from "@/components/auth/link-forms";
import { type LocaleParams, resolveLocale } from "@/i18n/params";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Auth.forgot" });
  return { title: t("title"), robots: { index: false } };
}

export default async function ForgotPasswordPage(props: LocaleParams) {
  await resolveLocale(props);
  return <ForgotPasswordForm />;
}
