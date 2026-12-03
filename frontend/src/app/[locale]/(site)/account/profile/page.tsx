import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { LoadError, PageHeader } from "@/components/account/bits";
import { DocumentsPanel, LicenseForm, NotificationPrefs, PasswordForm, PersonalForm } from "@/components/account/profile-forms";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { accountRead } from "@/lib/account/server";
import type { components } from "@/lib/api/schema";
import { isStaff } from "@/lib/auth/claims";
import { getMe, requireSession } from "@/lib/auth/session";

type Schemas = components["schemas"];

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Profile" });
  return { title: t("title"), robots: { index: false } };
}

export default async function ProfilePage(props: LocaleParams) {
  const locale = await resolveLocale(props);
  const t = await getTranslations({ locale, namespace: "Profile" });
  const session = await requireSession(locale, "/account/profile");
  const customer = !isStaff(session);
  const [me, profile, documents, prefs] = await Promise.all([
    getMe(session),
    customer ? accountRead<Schemas["CustomerProfile"]>("customers/me/profile/") : null,
    customer ? accountRead<Schemas["Document"][]>("customers/me/documents/") : null,
    accountRead<Schemas["Preference"]>("notifications/preferences/"),
  ]);
  if (!me) return <LoadError>{t("down")}</LoadError>;
  const f = await serverFormat(locale);

  return (
    <div className="grid gap-8">
      <PageHeader title={t("title")} subtitle={t("subtitle")} />
      <PersonalForm
        initial={{ full_name: me.user.full_name, phone: me.user.phone, preferred_language: me.user.preferred_language, email: me.user.email }}
      />
      {customer && profile ? <LicenseForm initial={profile} /> : null}
      {customer && documents ? (
        <DocumentsPanel documents={documents.map((doc) => ({ ...doc, added: f.date(doc.created_at) }))} />
      ) : null}
      {prefs ? <NotificationPrefs initial={{ email: prefs.email ?? true, whatsapp: prefs.whatsapp ?? false }} /> : null}
      <PasswordForm />
    </div>
  );
}
