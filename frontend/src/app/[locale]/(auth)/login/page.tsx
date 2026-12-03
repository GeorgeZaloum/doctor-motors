import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { type LoginNotice, LoginForm } from "@/components/auth/login-form";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { asIntent } from "@/lib/auth/claims";
import { first, type Search } from "@/lib/auth/search";

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Auth.login" });
  return { title: t("submit"), robots: { index: false } };
}

export default async function LoginPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  await resolveLocale(props);
  const search = await searchParams;
  const notice: LoginNotice = search.expired
    ? "expired"
    : search.signedout
      ? "signedOut"
      : search.verified
        ? "verified"
        : search.password_set
          ? "passwordSet"
          : null;
  return (
    <LoginForm
      next={first(search.next)}
      intent={asIntent(first(search.intent))}
      notice={notice}
      email={first(search.email, 254) ?? undefined}
    />
  );
}
