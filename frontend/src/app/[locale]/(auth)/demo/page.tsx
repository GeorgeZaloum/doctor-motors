import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { type DemoAccount, DemoSignIn } from "@/components/auth/demo-sign-in";
import { type LocaleParams, resolveLocale } from "@/i18n/params";

/**
 * One-click sign-in as every seeded demo account (python -m tools.demo.seed_demo). Exists only in development
 * or when DEMO_SIGN_IN=1 is set for a local demo build; anywhere else it is a plain 404.
 */
const enabled = () => process.env.NODE_ENV === "development" || process.env.DEMO_SIGN_IN === "1";

export const dynamic = "force-dynamic";

const DEMO_PASSWORD = "Demo-Motors-2026!";

type DemoRole = "system_admin" | "sales_manager" | "rental_manager" | "accountant" | "sales_agent" | "rental_agent" | "inspector" | "customer_ar" | "customer_en";

const ACCOUNTS: { email: string; role: DemoRole; home: string }[] = [
  { email: "admin@doctor-motors.demo", role: "system_admin", home: "/staff" },
  { email: "sales.manager@doctor-motors.demo", role: "sales_manager", home: "/staff" },
  { email: "rental.manager@doctor-motors.demo", role: "rental_manager", home: "/staff" },
  { email: "accountant@doctor-motors.demo", role: "accountant", home: "/staff" },
  { email: "sales.agent@doctor-motors.demo", role: "sales_agent", home: "/staff" },
  { email: "rental.agent@doctor-motors.demo", role: "rental_agent", home: "/staff" },
  { email: "inspector@doctor-motors.demo", role: "inspector", home: "/staff" },
  { email: "sami@doctor-motors.demo", role: "customer_ar", home: "/account" },
  { email: "lina@doctor-motors.demo", role: "customer_en", home: "/account" },
];

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Auth.demo" });
  return { title: t("title"), robots: { index: false, follow: false } };
}

export default async function DemoPage(props: LocaleParams) {
  if (!enabled()) notFound();
  const locale = await resolveLocale(props);
  const t = await getTranslations({ locale, namespace: "Auth.demo" });
  const accounts: DemoAccount[] = ACCOUNTS.map((a) => ({ email: a.email, label: t(`roles.${a.role}`), hint: t(`hints.${a.role}`), home: a.home }));
  return (
    <div className="grid gap-6">
      <div className="grid gap-2">
        <h1 className="font-display text-3xl font-semibold">{t("title")}</h1>
        <p className="text-muted-foreground">{t("subtitle")}</p>
      </div>
      <DemoSignIn accounts={accounts} password={DEMO_PASSWORD} failed={t("failed")} />
      <p className="text-xs text-muted-foreground">{t("note")}</p>
    </div>
  );
}
